INDEX_NAME = "en-wiki"
NUMBER_OF_SHARDS = 8

settings = {
    "number_of_shards": NUMBER_OF_SHARDS,
    "analysis": {
        "analyzer": {
            "std_english": {
                "tokenizer": "standard",
                "filter": ["lowercase", "stop", "eng_snow"],
                "char_filter": ["html_strip"],
            }
        },
        "filter": {"eng_snow": {"type": "snowball", "language": "English"}},
    },
}

mappings = {
    "properties": {
        "page_id": {"type": "keyword", "index": False},
        "page_title": {"type": "text", "analyzer": "std_english"},
        "page_redirect": {"type": "keyword", "index": False},
        "revision_id": {"type": "keyword"},
        "revision_timestamp": {"type": "date"},
        "contributor": {"type": "keyword"},
        "page_content": {"type": "text", "analyzer": "std_english"},
        "page_intro": {"type": "text", "index": False},
    }
}
