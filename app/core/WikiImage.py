class WikiImage:
    def __init__(
        self, data: bytes, name: str, source: str, page_title: str, mime_type: str
    ):
        self.data = data
        self.source = source
        self.name = name
        self.page_title = page_title
        self.mime_type = mime_type
