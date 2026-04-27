
from minio import Minio

from mtx_qa.s3.client import create_minio_client
from mtx_qa.utils.parallel import parallel_map


def download_video_files(bucket_name, object_name, download_path):
    """
    自动创建客户端进行文件下载, 线程安全
    """
    try:
        client = create_minio_client()  # 创建 MinIO 客户端
        
        # 下载文件
        client.fget_object(bucket_name, object_name, download_path)
        
        return True  # 下载成功
    
    except Exception as e:
        
        return False  # 下载失败