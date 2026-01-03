Useless wiki mirror to play with big data imports and caching.

Final app contains:

1. Elasticsearch index with ±25 million documents. where document == english wikipedia page
2. Fastapi backend that serves page content (article text + article images) as HTML
   - since wiki dumps don't contain html, page html and page images are downloaded from wiki api, then stored in Postgres to support content caching
3. Simple client app created with sveltekit

To run:

1. download:

   - enwiki-20251101-pages-articles-multistream.xml.bz2 ±23.9 GB
   - enwiki-20251101-pages-articles-multistream-index.txt.bz2 ±263.1 MB

   from [wiki dumps](https://dumps.wikimedia.org/enwiki/) to `./ingestion/data`

2. build elastic container:

```bash
cd ./elastic
docker-compose up -d

# copy created certificates
docker cp elasticstack_docker-es01-1:/usr/share/elasticsearch/config/certs/ca/ca.crt /tmp/.

# run a curl command to query the Elasticsearch node
curl --cacert /tmp/ca.crt -u elastic:changeme https://localhost:9200
```

3. run ingetsion script, this will take ±1 hour, created index has approx. 45 GB and contains 25 million documents

```bash
cd ./ingestion
uv run wiki_extract.py
```

4. build postgres container

```bash
cd ./postgres
docker-compose up -d
```

PGAdmin is available on: `http://localhost:5050`. Make sure to use `host.docker.internal` for Host name, when creating connection to postgres server

5. run fast api:

```bash
cd ./app
uv run fastapi dev main.py
```

6. run sveltekit web client:

```bash
cd ./ui-app
npm intall
npm run build
num run preview
```

Sources:

- https://dev.to/tobiasjc/understanding-the-wikipedia-dump-11f1
- https://www.elastic.co/blog/getting-started-with-the-elastic-stack-and-docker-compose
- https://www.tigerdata.com/learn/postgresql-performance-tuning-key-parameters
- https://docs.astral.sh/uv/guides/integration/fastapi/
