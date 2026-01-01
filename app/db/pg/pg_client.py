import asyncio
from uuid import uuid4

import asyncpg
from dotenv import dotenv_values

from ...core.WikiImage import WikiImage
from ...core.WikiPage import WikiPage


async def get_apg_pool():
    config = dotenv_values(".env")

    apg_pool = await asyncpg.create_pool(
        host="localhost",
        port=config["POSTGRES_PORT"],
        user=config["POSTGRES_USER"],
        password=config["POSTGRES_PASSWORD"],
        database=config["POSTGRES_DB_NAME"],
    )
    return apg_pool


async def get_page_html_from_cache(
    apg_pool: asyncpg.Pool, page_title: str
) -> str | None:
    async with apg_pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT html FROM wiki_page WHERE title = $1", page_title
        )

        return row


async def get_image_from_cache(
    apg_pool: asyncpg.Pool, page_title: str, image_name: str
):
    async with apg_pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT data, mime_type FROM wiki_image WHERE page_title = $1 and name = $2",
            page_title,
            image_name,
        )

        return row


async def cache(
    apg_pool: asyncpg.Pool, wikiPage: WikiPage, wiki_images: list[WikiImage]
):
    try:
        await asyncio.gather(
            *[insert_wiki_page(apg_pool, wikiPage), copy_images(apg_pool, wiki_images)]
        )
    except Exception as e:
        print("error", e)


async def insert_wiki_page(apg_pool: asyncpg.Pool, wikiPage: WikiPage) -> str:
    async with apg_pool.acquire() as conn:
        status = await conn.execute(
            """
                INSERT INTO wiki_page(id, title, html, revision_id) VALUES($1, $2, $3, $4)
            """,
            str(uuid4()),
            wikiPage.title,
            wikiPage.final_html,
            wikiPage.revision_id,
        )

        print("insert_wiki_page", status)
        return status


async def copy_images(apg_pool: asyncpg.Pool, wiki_images: list[WikiImage]) -> str:
    async def desync(wiki_images: list[WikiImage]):
        for wikiImage in wiki_images:
            yield (
                str(uuid4()),
                wikiImage.name,
                wikiImage.data,
                wikiImage.page_title,
                wikiImage.source,
                wikiImage.mime_type,
                len(wikiImage.data),
            )

    async with apg_pool.acquire() as conn:
        status = await conn.copy_records_to_table(
            table_name="wiki_image",
            records=desync(wiki_images),
            columns=[
                "id",
                "name",
                "data",
                "page_title",
                "source_url",
                "mime_type",
                "size_bytes",
            ],
        )

        print("copy_images", status)
        return status
