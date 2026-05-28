
from pathlib import Path
from typing import Any

import polars as pl
from rich import print as rprint

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
from mtx_qa.s3.client import Buckets, MinioClient

import json

# paths = mc.list_files("clips/734233/", Buckets.CLIP)
# rprint(paths)

csv_path = "tmp/hba.csv"
df = pl.read_csv(csv_path)

paths: list[str] = df["clip_uri"].to_list()
rprint(paths[:3])

download_dir = Path("tmp/hb")

file_paths = []
params_list = []

for obj_key in paths:
    download_path = download_dir / obj_key
    file_paths.append(Path(download_path))
    params_list.append({
        # 阶段参数
        TaskStage.S3: {
            "file_path": download_path.as_posix(),
            "object_name": obj_key,
            "bucket_name": Buckets.CLIP.value,
        }, 
    })

rprint("注册参数: ")
rprint(params_list[0])


input("请按回车确认注册到数据库...")

tm = TaskManager()
register_id = tm.register_tasks(
    file_paths=file_paths,
    task_params_list=params_list, 
    # batch_note="测试0504"
)

