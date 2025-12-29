from fastapi import FastAPI

from .routers import image, search

app = FastAPI()


app.include_router(image.router)
app.include_router(search.router)


@app.get("/")
def read_root():
    return {"response": "Hello this is testing api :D"}
