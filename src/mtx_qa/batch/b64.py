
import base64
from pathlib import Path

def encode_image(image_path: str| Path) -> str:
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")

def path_list_to_base64(pathlist: list[str| Path]) -> list[str]:
    return [encode_image(path) for path in pathlist]

