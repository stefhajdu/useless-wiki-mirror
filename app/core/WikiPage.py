from urllib import parse

from bs4 import BeautifulSoup, ResultSet


class WikiPage:
    def __init__(self, title: str, html: str, server_url: str):
        self.soup = BeautifulSoup(html, "html.parser")
        self.title = title
        self.server_url = server_url

        # self.soup is used
        self.revision_id = self.get_revision_id()
        self.content_soup = self.get_content_div()

        # self.content_soup is used
        self.img_tags = self.get_image_tags()
        self.image_urls = self.get_image_urls()
        self.update_image_src()
        self.final_html = self.get_final_html()

    def get_revision_id(self) -> str:
        try:
            href = self.soup.find("div", {"id": "bodyContent"}).find("a", dir="ltr")[
                "href"
            ]
            return parse.parse_qs(parse.urlparse(href).query)["oldid"][0]
        except Exception as e:
            return None

    def get_content_div(self) -> ResultSet:
        return self.soup.find("div", {"id": "bodyContent"})

    def get_image_tags(self, min_height=50, min_width=50):
        def custom_selector(tag):
            return (
                tag.name == "img"
                and tag.has_attr("width")
                and tag.has_attr("height")
                and int(tag.get("width")) >= min_width
                and int(tag.get("height")) >= min_height
            )

        return self.content_soup.find_all(custom_selector)

    def get_image_urls(self) -> list[str]:
        def prepend_https(url: str) -> str:
            return url if url.startswith("https") else "https:" + url

        urls = []
        for img_tag in self.img_tags:
            if img_tag.has_attr("src"):
                urls.append(prepend_https(img_tag["src"]))

            if img_tag.has_attr("srcset"):
                srcset_str = img_tag["srcset"]
                for srcset in srcset_str.split(","):
                    urls.append(prepend_https(srcset.split()[0]))

        return urls

    def update_image_src(self) -> str:
        for img_tag in self.img_tags:
            img_name = img_tag["src"].split("/")[-1]
            img_tag["src"] = f"{self.server_url}/page/{self.title}/image/{img_name}"

            new_srcset = []
            for srcset in img_tag["srcset"].split(", "):
                srcset = srcset.split()
                img_name = srcset[0].split("/")[-1]
                img_size = srcset[1]
                new_srcset.append(
                    [
                        f"{self.server_url}/page/{self.title}/image/{img_name}",
                        img_size,
                    ]
                )

            img_tag["srcset"] = ", ".join([" ".join(srcset) for srcset in new_srcset])
            img_tag.replace_with(img_tag)

    def get_final_html(self) -> str:
        return f"""
            <!DOCTYPE html>
            <html lang="en" dir="ltr">
                <head>
                    <title>{self.title}</title>
                </head>
                {str(self.content_soup)}
            </html>
        """
