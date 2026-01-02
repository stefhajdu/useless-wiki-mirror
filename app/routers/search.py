from contextlib import asynccontextmanager

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from ..db.elastic.es_client import get_async_es_client

es = {}


@asynccontextmanager
async def lifespan(router: APIRouter):
    es["client"] = await get_async_es_client()
    yield
    await es["client"].close()
    print("Elastic disconnected")


router = APIRouter(lifespan=lifespan)


class EsReuqest(BaseModel):
    index: str
    text: str
    start: int
    page_size: int


@router.post("/index_search")
async def index_search(es_request: EsReuqest):
    if es["client"] is not None:
        resp = await es["client"].search(
            **{
                "index": es_request.index,
                "query": {
                    "bool": {
                        "must_not": {"exists": {"field": "page_redirects"}},
                        "should": [
                            {
                                "match": {
                                    "page_title": {
                                        "query": es_request.text,
                                        "operator": "and",
                                        "boost": 2,
                                    }
                                }
                            },
                            {"match": {"page_content": {"query": es_request.text}}},
                        ],
                    },
                },
                "fields": [
                    "page_title",
                    "page_intro",
                ],
                "source": False,
                "from": es_request.start,
                "size": es_request.page_size,
            }
        )
        return resp
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Elastic connection not established.",
        )
