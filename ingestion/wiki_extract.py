import bz2
import io
import multiprocessing as mp
import os
import queue
import time
import uuid
import xml.sax

import elastic_queries
import nltk
from dotenv import dotenv_values
from elasticsearch import Elasticsearch, helpers
from wiki_index import process_index_file
from wikitextparser import remove_markup

try:
    nltk.data.find("tokenizers/punkt_tab")
except LookupError:
    nltk.download("punkt_tab")


class XMLSAXParser(xml.sax.ContentHandler):
    def __init__(self):
        super().__init__()

        self.read_stack = []
        self.page_id = None
        self.page_title = None
        self.page_redirect = None
        self.revision_id = None
        self.revision_timestamp = None
        self.contributor = None
        self.page_ns = None
        self.page_content = None

        self.page_count = 0
        self.elastic_docs = []
        self.in_page = False

    def startElement(self, tag_name, attributes):
        self.text_aggregate = []

        if tag_name == "page":
            self.page_redirect = None
            self.page_title = None
            self.page_id = None
            self.page_ns = None
            self.revision_id = None
            self.revision_timestamp = None
            self.contributor = None
            self.page_content = None
            self.in_page = True

        if tag_name == "redirect":
            self.page_redirect = attributes["title"]

        self.read_stack.append(tag_name)

    def endElement(self, tag_name):
        if (len(self.read_stack) > 0) and (tag_name == self.read_stack[-1]):
            del self.read_stack[-1]
        else:
            raise Exception(
                "Tag ({}) does not match open tag ({}).".format(
                    tag_name, self.read_stack[-1]
                )
            )

        element_string = "".join(self.text_aggregate)

        if tag_name == "page":
            try:
                self.elastic_docs.append(self._page_to_elastic_index_action())
            except ValueError as e:
                print(e)
            finally:
                self.in_page = False
        else:
            if self.in_page:
                if self.read_stack[-1] == "page":
                    if tag_name == "title":
                        self.page_title = element_string
                    elif (tag_name == "id") and self.read_stack[-1]:
                        self.page_id = int(element_string)
                    elif tag_name == "ns":
                        self.page_ns = int(element_string)
                elif self.read_stack[-1] == "revision":
                    if tag_name == "id":
                        self.revision_id = element_string
                    if tag_name == "timestamp":
                        self.revision_timestamp = element_string
                    if tag_name == "text":
                        self.page_content = element_string
                elif self.read_stack[-1] == "contributor":
                    if tag_name == "username":
                        self.contributor = element_string

    text_aggregate = []

    def characters(self, content):
        if self.in_page:
            self.text_aggregate.append(content)

    def _page_to_elastic_index_action(self) -> dict[str:str]:
        try:
            clean_content = remove_markup(self.page_content)
            intro = " ".join(nltk.sent_tokenize(clean_content)[:10]).replace("\n", "")
            return {
                "_index": elastic_queries.INDEX_NAME,
                "_op_type": "index",
                "_id": uuid.uuid4(),
                "_source": {
                    "page_id": self.page_id,
                    "page_ns": self.page_ns,
                    "page_title": self.page_title,
                    "page_redirects": self.page_redirect,
                    "revision_id": self.revision_id,
                    "revision_timestamp": self.revision_timestamp,
                    "contributor": self.contributor,
                    "page_content": clean_content,
                    "page_intro": intro,
                },
            }
        except Exception as e:
            raise ValueError(f"Invalid wiki page {self.page_title}") from e


def worker(
    pages_source: str,
    task_queue: mp.Queue,
    task_queue_lock,
    progress,
    total_tasks: int,
):
    config = dotenv_values(".env")

    stream_filehandle = open(pages_source, "rb")
    es = Elasticsearch(
        "https://localhost:9200",
        ca_certs=config["CA_CERT"],
        basic_auth=("elastic", config["ELASTIC_PASSWORD"]),
    )

    if not es.ping():
        raise ValueError("Connection to elastic search failed")

    tasks_processed = 0
    start = time.perf_counter()
    try:
        while True:
            try:
                task_queue_lock.acquire()
                stream_offset = task_queue.get(block=False)
            finally:
                task_queue_lock.release()

            process_stream_offset(es, stream_filehandle, stream_offset)
            tasks_processed += 1

    except queue.Empty:
        return
    finally:
        total = time.perf_counter() - start
        with progress.get_lock():
            progress.value += tasks_processed
            print(
                f"+ {tasks_processed} in {total:.5f} | {progress.value}/{total_tasks} | Worker process shutting down"
            )
        stream_filehandle.close()
        es.close()


def process_stream_offset(es, stream_filehandle, stream_offset: int):
    stream_filehandle.seek(stream_offset)
    decompressor = bz2.BZ2Decompressor()

    output = [b"<pages>"]
    while not decompressor.eof:
        output.append(decompressor.decompress(stream_filehandle.read(65536)))
    output.append(b"</pages>")

    contents = b"".join(output)
    index_actions = process_stream_contents(contents)

    helpers.bulk(es, index_actions)


def process_stream_contents(contents: bytes) -> list[dict[str:str]]:
    reader = XMLSAXParser()
    byte_stream = io.BytesIO(contents)
    try:
        xml.sax.parse(byte_stream, reader)
    finally:
        byte_stream.close()

    return reader.elastic_docs


def run_parallel_processing(num_processes: int, tasks: list[int], source: str):
    chunk_size = 2**15 - 1
    progress = mp.Value("i", 0)
    for pos in range(0, len(tasks), chunk_size):
        task_chunk = tasks[pos : pos + chunk_size]

        task_queue = mp.Queue()
        task_queue_lock = mp.Lock()

        for task in task_chunk:
            task_queue.put(task)

        jobs = []
        for _ in range(num_processes):
            p = mp.Process(
                target=worker,
                args=(
                    source,
                    task_queue,
                    task_queue_lock,
                    progress,
                    len(offsets),
                ),
            )
            p.start()
            jobs.append(p)

        for job in jobs:
            job.join()


if __name__ == "__main__":
    dir = os.path.dirname(os.path.realpath(__file__))
    offsets = process_index_file(
        os.path.join(dir, "data"),
        "enwiki-20251101-pages-articles-multistream-index.txt.bz2",
        True,
    )
    pages_source = os.path.join(
        dir, "data", "enwiki-20251101-pages-articles-multistream.xml.bz2"
    )

    config = dotenv_values(".env")
    es_client = Elasticsearch(
        "https://localhost:9200",
        ca_certs=config["CA_CERT"],
        basic_auth=("elastic", config["ELASTIC_PASSWORD"]),
    )

    if not es_client.ping():
        raise ValueError("Connection to elastic search failed")

    resp = es_client.indices.exists(
        index=elastic_queries.INDEX_NAME,
    )

    if resp:
        es_client.indices.delete(index=elastic_queries.INDEX_NAME)

    es_client.indices.create(
        index=elastic_queries.INDEX_NAME,
        settings=elastic_queries.settings,
        mappings=elastic_queries.mappings,
    )

    es_client.close()

    mp.freeze_support()
    run_parallel_processing(12, offsets, pages_source)
