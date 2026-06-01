from enum import Enum
import os
from pathlib import Path

from dotenv import load_dotenv
from minio import Minio
from rich import print as rprint


# 加载环境变量
load_dotenv(override=True)

ak = os.getenv(key="ak")
sk = os.getenv(key="sk")

assert ak is not None
assert sk is not None

# 创建默认配置
MINIO_CFG = {
    "endpoint": "internal.s3-cn-wlcb.ufileos.com",
    "access_key": ak,
    "secret_key": sk,
    "secure": False
}

# 定义存储桶枚举
class Buckets(str, Enum):
    SRC = "synadata-source-wlcb"
    OUTPUT = "synadata-output-wlcb"
    CLIP = "synadata-clip"


class MinioClient:
    """MinIO客户端类，内部共享配置并确保每次调用创建新实例"""
    
    MB2B = 1024 * 1024
    B2MB = 1 / MB2B
    
    def __init__(self, cfg: dict = MINIO_CFG):
        """
        初始化MinIO客户端
        
        Args:
            cfg: MinIO配置字典
        """
        self.cfg = cfg
        self.buckets = Buckets
    
    def _create_client(self) -> Minio:
        """创建一个新的MinIO客户端实例"""
        return Minio(
            endpoint=self.cfg["endpoint"],
            access_key=self.cfg["access_key"],
            secret_key=self.cfg["secret_key"],
            secure=self.cfg["secure"]
        )
    
    def list_files(
        self,
        prefix: str | Path,
        bucket_name: Buckets = Buckets.SRC,
        recursive: bool = False
    ) -> list[str]:
        """
        列出MinIO存储桶中的文件
        
        Args:
            prefix: 文件路径前缀
            bucket_name: 存储桶名称，默认SRC
            recursive: 是否递归列出子目录，默认False
            
        Returns:
            包含文件信息的列表，每个元素为一个字典，包含文件名、大小、修改时间等信息
        """
        prefix = str(prefix)
        if prefix and not prefix.endswith("/"):
            prefix += "/"  # S3 风格路径需要以 / 结尾才能查询到这个目录下的所有文件
        try:
            client = self._create_client()
            objects = client.list_objects(
                bucket_name=bucket_name.value,
                prefix=prefix,
                recursive=recursive
            )
            return [obj.object_name for obj in objects if (obj.object_name is not None)]
        except Exception as e:
            rprint(f"列出文件失败: {e}")
            return []
    
    def upload_bytes(
        self,
        data: bytes | str,
        object_name: str | Path,
        bucket_name: Buckets = Buckets.SRC,
        content_type: str = "application/octet-stream",
        metadata: dict | None = None
    ) -> bool:
        """
        上传字节数据到MinIO存储桶
        
        Args:
            data: 要上传的数据（bytes或字符串）
            object_name: 对象名称
            bucket_name: 存储桶名称，默认SRC
            content_type: 文件内容类型，默认为application/octet-stream
            metadata: 可选的元数据字典
            
        Returns:
            上传是否成功
        """
        from io import BytesIO
        
        object_name = str(object_name)
        try:
            if isinstance(data, str):
                data = data.encode('utf-8')
            
            client = self._create_client()
            client.put_object(
                bucket_name=bucket_name.value,
                object_name=str(object_name),
                data=BytesIO(data),
                length=len(data),
                content_type=content_type,
                metadata=metadata
            )
            return True
        except Exception as e:
            print(f"上传失败: {e}")
            return False

    def upload_file(
        self,
        file_path: str | Path,
        object_name: str | Path,
        bucket_name: Buckets = Buckets.SRC,
        content_type: str = "application/octet-stream",
        metadata: dict | None = None
    ) -> bool:
        """
        上传文件到MinIO存储桶
        
        Args:
            file_path: 本地文件路径
            object_name: 对象名称
            bucket_name: 存储桶名称，默认SRC
            content_type: 文件内容类型，默认为application/octet-stream
            metadata: 可选的元数据字典
            
        Returns:
            上传是否成功
        """
        client = self._create_client()
        file_path = Path(file_path)
        object_name = str(object_name)
        
        # 检查文件是否存在
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        try:
            # 上传文件
            client.fput_object(
                bucket_name=bucket_name.value,
                object_name=str(object_name),
                file_path=str(file_path),
                content_type=content_type,
                metadata=metadata
            )
            return True
        except Exception as e:
            print(f"上传失败: {e}")
            return False
    
    def download_file(
        self,
        file_path: str | Path,
        object_name: str | Path,
        bucket_name: Buckets = Buckets.SRC
    ) -> bool:
        """
        从MinIO下载文件
        
        Args:
            file_path: 本地保存路径
            bucket_name: 存储桶名称，默认SRC   
            object_name: 对象名称
            
        Returns:
            下载是否成功
        """
        object_name = Path(object_name)
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            client = self._create_client()
            client.fget_object(
                bucket_name=bucket_name.value,
                object_name=str(object_name),
                file_path=str(file_path)
            )
            return True
        except Exception as e:
            print(f"下载失败: {e}")
            return False
    
    def gen_presigned_url(
        self,
        object_name: str | Path,
        bucket_name: Buckets = Buckets.SRC,
        expires_hours: int = 24
    ) -> str:
        """
        生成预签名URL，用于临时访问私有对象
        
        Args:
            bucket_name: 存储桶名称
            object_name: 对象名称
            expires_hours: URL有效期（小时），默认24小时
            
        Returns:
            预签名URL字符串
        """
        from datetime import timedelta
        
        client = self._create_client()
        object_name = str(object_name)
        try:
            # 将小时转换为timedelta
            expiration = timedelta(hours=expires_hours)
            
            presigned_url = client.presigned_get_object(
                bucket_name=bucket_name.value,
                object_name=object_name,
                expires=expiration
            )
            
            return presigned_url
        except Exception as e:
            print(f"生成预签名URL失败: {e}")
            return ""
    
    def file_exists(
        self,
        object_name: str | Path,
        bucket_name: Buckets = Buckets.SRC
    ) -> bool:
        """
        检查MinIO中是否存在指定对象
        
        Args:
            bucket_name: 存储桶名称
            object_name: 对象名称
            
        Returns:
            对象是否存在
        """
        client = self._create_client()
        try:  # 尝试获取对象信息
            client.stat_object(bucket_name=bucket_name.value, object_name=str(object_name))
            return True
        except Exception:
            return False

    def get_file_size(
        self,
        object_name: str | Path,
        bucket_name: Buckets = Buckets.SRC
    ) -> int | None:
        """
        获取MinIO中指定对象的文件大小（字节数）
        
        Args:
            object_name: 对象名称
            bucket_name: 存储桶名称，默认SRC
            
        Returns:
            文件大小（字节），如果不存在则返回None
        """
        client = self._create_client()
        try:
            stat = client.stat_object(bucket_name=bucket_name.value, object_name=str(object_name))
            return stat.size
        except Exception as e:
            print(f"获取文件大小失败: {e}")
            return None


if __name__ == "__main__":
    
    s3_dir = "test/vids/"
    
    client = MinioClient()
    files = client.list_files(s3_dir, Buckets.SRC)
    rprint(files)
    
    file_mb = client.get_file_size(files[0], Buckets.SRC)
    if file_mb:
        rprint(file_mb * client.B2MB)
    
    # url = []
    # for file in files:
    #     url.append(client.gen_presigned_url(file))
    
    # rprint(url)