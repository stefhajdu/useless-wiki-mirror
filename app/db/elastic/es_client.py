from dotenv import dotenv_values
from elasticsearch import AsyncElasticsearch


async def get_async_es_client():
    config = dotenv_values(".env")
    es_client = AsyncElasticsearch(
        config["ELASTIC_URL"],
        ca_certs=config["CA_CERT"],
        basic_auth=("elastic", config["ELASTIC_PASSWORD"]),
    )

    ping = await es_client.ping()
    if not ping:
        raise ValueError("Connection to elastic search failed")

    resp = await es_client.indices.exists(
        index=config["INDEX_NAME"],
    )

    if not resp.meta.status == 200:
        exit(1)

    return es_client
