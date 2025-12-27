import bz2
import io
import os
import xml.sax

import nltk
from wiki_index import process_index_file
from wikitextparser import remove_markup

try:
    nltk.data.find("tokenizers/punkt_tab")
except LookupError:
    nltk.download("punkt_tab")


def worker(pages_source: str, stream_offsets: set[int]):
    for stream_offset in stream_offsets:
        stream_filehandle = open(pages_source, "rb")

        stream_filehandle.seek(stream_offset)
        decompressor = bz2.BZ2Decompressor()

        output = [b"<pages>"]
        while not decompressor.eof:
            output.append(decompressor.decompress(stream_filehandle.read(65536)))
        output.append(b"</pages>")

        contents = b"".join(output)
        process_stream_contents(contents)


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
                _ = page_tags_to_doc(
                    self.page_id,
                    self.page_ns,
                    self.page_title,
                    self.page_redirect,
                    self.revision_id,
                    self.revision_timestamp,
                    self.contributor,
                    self.page_content,
                )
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


def page_tags_to_doc(
    page_id: str,
    page_ns: str,
    page_title: str,
    page_redirect: str | None,
    revision_id: str,
    revision_timestamp: str,
    contributor: str,
    page_content: str,
) -> dict[str:str]:
    try:
        clean_content = remove_markup(page_content)
        intro = " ".join(nltk.sent_tokenize(clean_content)[:10])
        return {
            "page_id": page_id,
            "page_ns": page_ns,
            "page_title": page_title,
            "page_redirects": page_redirect,
            "revision_id": revision_id,
            "revision_timestamp": revision_timestamp,
            "contributor": contributor,
            "page_content": clean_content,
            "page_intro": intro,
        }
    except Exception as e:
        raise ValueError(f"Invalid wiki page {page_title}") from e


def process_stream_contents(contents: bytes):
    reader = XMLSAXParser()
    byte_stream = io.BytesIO(contents)
    try:
        xml.sax.parse(byte_stream, reader)
    finally:
        byte_stream.close()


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
    worker(pages_source, set([offsets[101]]))
