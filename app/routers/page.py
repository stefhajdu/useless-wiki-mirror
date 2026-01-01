import asyncio
import os
from contextlib import asynccontextmanager

import aiofiles
import aiohttp
import magic
from dotenv import dotenv_values
from fastapi import APIRouter, HTTPException, Response, responses, status
from fastapi.concurrency import run_in_threadpool
from tenacity import (
    RetryError,
    retry,
    retry_if_result,
    stop_after_attempt,
    wait_exponential,
)

from ..core.WikiPage import WikiPage

http_client = {}
server_metadata = {}


@asynccontextmanager
async def lifespan(router: APIRouter):
    config = dotenv_values(".env")
    http_client["aio_session_wiki"] = aiohttp.ClientSession(
        headers={"User-Agent": config["WIKI_AGENT"]}
    )
    http_client["aio_session_wiki_upload"] = aiohttp.ClientSession(
        headers={"User-Agent": config["WIKI_AGENT"]}
    )
    server_metadata["url"] = config["URL"]
    yield
    await http_client["aio_session_wiki"].close()
    await http_client["aio_session_wiki_upload"].close()
    print("HTTP Client sessions closed")


router = APIRouter(lifespan=lifespan)


image_cache = {}


@router.get("/page/{page_title}")
async def get_page(page_title: str):
    wiki_page_html = await get_page_from_cache(page_title)

    if wiki_page_html:
        return responses.PlainTextResponse(wiki_page_html)
    else:
        wiki_page_html = await get_page_from_host(page_title)
        wikiPage = await run_in_threadpool(
            create_page, page_title, wiki_page_html, server_metadata["url"]
        )

        images = await get_images(wikiPage.image_urls)
        image_cache[page_title] = images

        # await cache_wiki_html(wikiPage.final_html, wikiPage.title)
        return responses.PlainTextResponse(wikiPage.final_html)


@router.get("/page/{page_title}/image/{image_name}")
def get_page_image(page_title: str, image_name: str):
    if page_title in image_cache:
        if image_name in image_cache[page_title]:
            image_bytes = image_cache[page_title][image_name]
            mime_type = magic.from_buffer(image_bytes, mime=True)
            return Response(
                content=image_cache[page_title][image_name], media_type=mime_type
            )
    else:
        basedir = os.path.join(os.path.dirname(__file__), "..")

        file_path = os.path.join(basedir, "tmp", "images", image_name)
        if os.path.isfile(file_path):
            with open(file_path, "rb") as f:
                data = f.read()

            mime_type = magic.from_file(file_path, mime=True)
            return Response(content=data, media_type=mime_type)
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{image_name} not found",
            )


async def get_page_from_cache(page_title: str) -> str | None:
    basedir = os.path.join(os.path.dirname(__file__), "..")
    html_cache_path = os.path.join(basedir, "tmp", "pages", f"{page_title}.html")

    try:
        async with aiofiles.open(html_cache_path, mode="r") as handle:
            content = await handle.read()
            return content
    except FileNotFoundError:
        return None


async def get_page_from_host(page_title: str) -> str:
    async with http_client["aio_session_wiki"].get(
        url=f"https://en.wikipedia.org/wiki/{page_title}"
    ) as resp:
        if resp.status != 200:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid page title {page_title}",
            )

        wiki_page_html = await resp.text()
        return wiki_page_html


def create_page(page_title: str, html: str, server_url: str) -> WikiPage:
    return WikiPage(title=page_title, html=html, server_url=server_url)


async def cache_wiki_html(html: str, page_title: str) -> None:
    basedir = os.path.join(os.path.dirname(__file__), "..")
    html_cache_path = os.path.join(basedir, "tmp", "pages", f"{page_title}.html")

    async with aiofiles.open(html_cache_path, mode="w") as handle:
        await handle.write(html)


async def get_images(image_urls: list[str]) -> dict[str, bytes]:
    semaphore = asyncio.Semaphore(10)

    images = {
        res[0]: res[1]
        for res in await asyncio.gather(
            *[get_image(semaphore, url, url.split("/")[-1]) for url in image_urls],
            return_exceptions=True,
        )
        if not isinstance(res, RetryError)
    }

    return images


def too_many_request(value):
    if isinstance(value, HTTPException):
        if value.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            return True

    return False


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=5),
    stop=stop_after_attempt(3),
    retry=retry_if_result(too_many_request),
)
async def get_image(
    sem: asyncio.Semaphore, url: str, image_name: str
) -> tuple[str, bytes]:
    async with sem:
        async with http_client["aio_session_wiki_upload"].get(url) as response:
            if response.status == 200:
                image_bytes = await response.read()
                return image_name, image_bytes
            elif response.status == 429:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                )
