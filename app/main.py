from fastapi import FastAPI

from .routers import page, search

app = FastAPI()


app.include_router(search.router)
app.include_router(page.router)


@app.get("/")
def read_root():
    return {"response": "Hello this is testing api :D"}
