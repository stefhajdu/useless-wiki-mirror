import bz2
import os


def process_index_file(index_source_dir: str, dump: str, persist: bool):
    index_offsets_persisted = os.path.join(index_source_dir, "offsets.txt")

    if os.path.exists(index_offsets_persisted):
        try:
            index_filehandle = open(index_offsets_persisted, "r")
            offset_strings = index_filehandle.readlines()
            sorted_offset_strings = [int(offset) for offset in offset_strings]
            return sorted_offset_strings
        finally:
            index_filehandle.close()

    index_file = bz2.BZ2File(os.path.join(index_source_dir, dump))
    stream_offsets = set()

    try:
        for line in index_file:
            offset = int(line.decode("utf-8").split(":")[0])
            stream_offsets.add(offset)
    finally:
        index_file.close()

    sorted_stream_offsets = sorted(stream_offsets)

    if persist:
        try:
            offset_output_filehandle = open(index_offsets_persisted, "w")
            sorter_stream_offset_strings = [
                str(offset) for offset in sorted_stream_offsets
            ]
            sorter_stream_offset_string = "\n".join(sorter_stream_offset_strings)

            offset_output_filehandle.write(sorter_stream_offset_string)
        finally:
            offset_output_filehandle.close()


if __name__ == "__main__":
    dir = os.path.dirname(os.path.realpath(__file__))
    process_index_file(
        os.path.join(dir, "data"),
        "enwiki-20251101-pages-articles-multistream-index.txt.bz2",
        True,
    )
