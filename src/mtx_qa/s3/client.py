
import os

from dotenv import load_dotenv
from minio import Minio


load_dotenv(override=True)

ak = os.getenv(key="ak")
sk = os.getenv(key="sk")

assert ak is not None
assert sk is not None

endpoint = "internal.s3-cn-wlcb.ufileos.com"

# 创建客户端
minio_client = Minio(
    endpoint=endpoint,
    access_key=ak,
    secret_key=sk,
    secure=False
)


