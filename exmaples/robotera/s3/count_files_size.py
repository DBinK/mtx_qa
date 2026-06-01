
from pathlib import Path

import polars as pl
from rich import print as rprint

from mtx_qa.s3.client import MinioClient, Buckets
from mtx_qa.utils.recorder import Recorder
from mtx_qa.utils.parallel import parallel_map

# 从 csv 读取路径
csv_path = "tmp/hbf.csv"
df = pl.read_csv(csv_path)
paths = df["clip_uri"].to_list()
paths = [Path(path) for path in paths]

rprint(f"从 {csv_path} 找到 {len(paths)} 个视频路径")
rprint(paths[:3])

jsonl_path = "tmp/size/size.jsonl"
rec = Recorder(jsonl_path, auto_backup=False)

s3 = MinioClient()
bkt = Buckets.CLIP

def get_file_size(path):
    size_bytes= s3.get_file_size(path, bkt)
    rec.record({"bucket": bkt,"path": path.as_posix(), "bytes": size_bytes})
    return size_bytes if size_bytes else 0

# size_list = parallel_map(
#     func=get_file_size,
#     iterable=paths,
#     num_workers=196,
#     use_process=False,
#     show_progress=True,
#     per_task_timeout=60,
# )

jsonl_path = "tmp/size/size.jsonl"
df = pl.read_ndjson(jsonl_path)

count = float(df["bytes"].sum())

count_mb = count * s3.B2MB
count_gb = count_mb / 1024

rprint(count_mb)  # 932 GB
