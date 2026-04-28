import base64
import cv2
import numpy as np
from pathlib import Path

def encode_img_path(image_path: str | Path) -> str:
    """ 将图片路径转换为 Base64 """
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")

def path_list_to_base64(pathlist: list[str | Path]) -> list[str]:
    """ 将图片路径列表转换为 Base64 列表 """
    return [encode_img_path(path) for path in pathlist]

def encode_img_cv2(image: np.ndarray) -> str:
    """
    将 OpenCV 图像（NumPy 数组）编码为 Base64 字符串。
    """
    _, buffer = cv2.imencode('.png', image)
    return base64.b64encode(buffer).decode("utf-8")

def cv2_list_to_base64(img_list: list[np.ndarray]) -> list[str]:
    """
    将 OpenCV 图像列表批量编码为 Base64 字符串列表。
    """
    return [encode_img_cv2(img) for img in img_list]