import json
import os

import magic
from fastapi import FastAPI, Response

app = FastAPI()


@app.get("/")
def read_root():
    return {"response": "Hello this is testing api :D"}


@app.get("/image/{image_name}")
def get_image(image_name: str):
    basedir = os.path.join(os.path.dirname(__file__), "..")

    file_path = os.path.join(basedir, "sandbox", "images", image_name)
    if os.path.isfile(file_path):
        with open(file_path, "rb") as f:
            data = f.read()

        mime_type = magic.from_file(file_path, mime=True)
        return Response(content=data, media_type=mime_type)
    else:
        return Response(
            content=json.dumps({"Error": "Invalid path"}),
            status_code=404,
            media_type="application/json",
        )
