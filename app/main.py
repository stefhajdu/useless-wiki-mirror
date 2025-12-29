from contextlib import asynccontextmanager

from fastapi import FastAPI

from .routers import image, search

app = FastAPI()


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("lapi router lifespan")


app.include_router(image.router)
app.include_router(search.router)


@app.get("/")
def read_root():
    return {"response": "Hello this is testing api :D"}
