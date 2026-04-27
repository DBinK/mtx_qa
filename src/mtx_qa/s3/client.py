
import os

from dotenv import load_dotenv
from minio import Minio


# 加载环境变量
load_dotenv(override=True)

ak = os.getenv(key="ak")
sk = os.getenv(key="sk")

assert ak is not None
assert sk is not None

# 创建默认配置
minio_cfg = {
    "endpoint": "internal.s3-cn-wlcb.ufileos.com",
    "access_key": ak,
    "secret_key": sk,
    "secure": False
}

def create_minio_client(cfg: dict = minio_cfg) -> Minio:
    """
    创建 MinIO 客户端实例。注意: MinIO 实例不是线程安全的，不能在多个线程间共享同一个实例, 请使用 create_minio_client 创建多个实例
    
    Args:
        cfg: 配置字典
        
    Returns:
        MinIO 客户端实例
    """
    return Minio(
        endpoint=cfg["endpoint"],
        access_key=cfg["access_key"],
        secret_key=cfg["secret_key"],
        secure=cfg["secure"]
    )

# 注意: MinIO 实例不是线程安全的，不能在多个线程间共享同一个实例
# 可用上面的 create_minio_client 快速创建多个实例
# minio_client = create_minio_client(minio_cfg)

