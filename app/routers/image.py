import os

import magic
from fastapi import APIRouter, HTTPException, Response, status

router = APIRouter()


@router.get("/image/{image_name}")
def get_image_route(image_name: str):
    basedir = os.path.join(os.path.dirname(__file__), "..")

    file_path = os.path.join(basedir, "sandbox", "images", image_name)
    if os.path.isfile(file_path):
        with open(file_path, "rb") as f:
            data = f.read()

        mime_type = magic.from_file(file_path, mime=True)
        return Response(content=data, media_type=mime_type)
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{image_name} not found",
        )
