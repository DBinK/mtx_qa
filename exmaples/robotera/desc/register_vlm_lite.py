
from pathlib import Path

import polars as pl
from rich import print as rprint

from mtx_qa.custom.robotera.prepare_clip import build_lite_clips_from_vid_path_list
from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
from mtx_qa.utils.files import find_files
from mtx_qa.vlm.config import ModelID

import json

# # 从视频目录读取路径
# input_dir = Path("/home/ubuntu/Synadata_dev/jim/xd/manifest/downloads_0524_二次校验_合格_错误标签")

# paths = find_files(input_dir, suffixes=[".mp4", ".avi", ".mov"])

# rprint(f"从 {input_dir.name} 找到 {len(paths)} 个视频路径")
# rprint(paths[:3])

# 从 csv 读取路径
csv_path = "tmp/hba.csv"
df = pl.read_csv(csv_path)
paths = df["absolute_path"].to_list()
paths = [Path(path) for path in paths]

rprint(f"从 {csv_path} 找到 {len(paths)} 个视频路径")
rprint(paths[:3])

# 组装所有视频片段信息 (无预标注信息, 仅路径和视频时长)
clips_list = build_lite_clips_from_vid_path_list(paths)

file_paths: list[Path] = []
params_list: list[dict] = []

for clip in clips_list:
    file_paths.append(Path(clip.path))
    params_list.append({
        # 阶段参数
        TaskStage.VLM: {
            "model_id": ModelID.V5090,
            "num_frames": 5,
            # "interval_sec": 1,  # 注: num_frames / interval_sec 这两个参数只能二选一
            "clip_dict": clip.to_dict(),
        }, 
    })

rprint("注册参数: ")
rprint(params_list[0])


input("请按回车确认注册到数据库...")


db_path="data/db/tasks.db"
tm = TaskManager(db_path)

register_id = tm.register_tasks(
    file_paths=file_paths,
    task_params_list=params_list, 
    # batch_note="测试0504"
)

