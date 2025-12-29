from contextlib import asynccontextmanager

from fastapi import APIRouter, HTTPException, status

from ..db.elastic.es_connection import get_async_es_client

es = {}


@asynccontextmanager
async def lifespan(router: APIRouter):
    es["client"] = await get_async_es_client()
    yield
    await es["client"].close()
    print("Elastic disconnected")


router = APIRouter(lifespan=lifespan)


@router.get("/index_search")
async def index_search(index: str, query_str: str, page_start: int, page_size: int):
    if es["client"] is not None:
        resp = await es["client"].search(
            **{
                "index": index,
                "query": {
                    "bool": {
                        "must_not": {"exists": {"field": "page_redirects"}},
                        "should": [
                            {
                                "match": {
                                    "page_title": {
                                        "query": query_str,
                                        "operator": "and",
                                        "boost": 2,
                                    }
                                }
                            },
                            {"match": {"page_content": {"query": query_str}}},
                        ],
                    },
                },
                "fields": ["page_title"],
                "source": False,
                "from": page_start,
                "size": page_size,
            }
        )
        return resp
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Index connection not established",
        )
