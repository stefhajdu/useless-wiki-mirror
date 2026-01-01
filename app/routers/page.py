import asyncio
from contextlib import asynccontextmanager
from urllib import parse

import aiohttp
from dotenv import dotenv_values
from fastapi import (
    APIRouter,
    BackgroundTasks,
    HTTPException,
    Response,
    responses,
    status,
)
from fastapi.concurrency import run_in_threadpool
from tenacity import (
    RetryError,
    retry,
    retry_if_result,
    stop_after_attempt,
    wait_exponential,
)

from ..core.WikiImage import WikiImage
from ..core.WikiPage import WikiPage
from ..db.pg.pg_client import (
    cache,
    get_apg_pool,
    get_image_from_cache,
    get_page_html_from_cache,
)

client = {}
server_metadata = {}


@asynccontextmanager
async def lifespan(router: APIRouter):
    config = dotenv_values(".env")

    client["aio_session_wiki"] = aiohttp.ClientSession(
        headers={"User-Agent": config["WIKI_AGENT"]}
    )
    client["aio_session_wiki_upload"] = aiohttp.ClientSession(
        headers={"User-Agent": config["WIKI_AGENT"]}
    )
    server_metadata["url"] = config["URL"]
    client["apg_pool"] = await get_apg_pool()

    yield

    await client["aio_session_wiki"].close()
    await client["aio_session_wiki_upload"].close()
    await client["apg_pool"].close()
    print("HTTP Client sessions closed")


router = APIRouter(lifespan=lifespan)


image_cache: dict[str : dict[str:WikiImage]] = {}


@router.get("/page/{page_title}")
async def get_page(page_title: str, cache_tasks: BackgroundTasks):
    cached_page = await get_page_html_from_cache(client["apg_pool"], page_title)

    if cached_page:
        return responses.PlainTextResponse(cached_page.get("html"))
    else:
        wiki_page_html = await get_page_from_host(page_title)
        wikiPage = await run_in_threadpool(
            create_page, page_title, wiki_page_html, server_metadata["url"]
        )

        image_cache[page_title] = await get_images(
            image_urls=wikiPage.image_urls, page_title=page_title
        )

        cache_tasks.add_task(cache_wrapper, wikiPage)
        # await cache(client["apg_pool"], wikiPage, image_cache[page_title].values())
        return responses.PlainTextResponse(wikiPage.final_html)


@router.get("/page/{page_title}/image/{image_name}")
async def get_page_image(page_title: str, image_name: str):
    if page_title in image_cache:
        if image_name in image_cache[page_title]:
            wikiImage = image_cache[page_title][image_name]
            return Response(content=wikiImage.data, media_type=wikiImage.mime_type)
    else:
        cached_img = await get_image_from_cache(
            client["apg_pool"], page_title, image_name
        )
        if cached_img:
            return Response(
                content=cached_img.get("data"), media_type=cached_img.get("mime_type")
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Image {image_name} for page: {page_title} not found",
            )


async def get_page_from_host(page_title: str) -> str:
    async with client["aio_session_wiki"].get(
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


async def get_images(image_urls: list[str], page_title: str) -> dict[str, WikiImage]:
    semaphore = asyncio.Semaphore(10)

    images = {
        res["name"]: WikiImage(page_title=page_title, **res)
        for res in await asyncio.gather(
            *[
                get_image(semaphore, url, parse.unquote(url).split("/")[-1])
                for url in image_urls
            ],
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
) -> dict[str : str | bytes] | RetryError:
    async with sem:
        async with client["aio_session_wiki_upload"].get(url) as response:
            if response.status == 200:
                image_bytes = await response.read()
                return {
                    "data": image_bytes,
                    "name": image_name,
                    "source": url,
                    "mime_type": response.content_type,
                }
            elif response.status == 429:
                return HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            else:
                return HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                )


async def cache_wrapper(wikiPage: WikiPage):
    await cache(client["apg_pool"], wikiPage, image_cache[wikiPage.title].values())
    del image_cache[wikiPage.title]
