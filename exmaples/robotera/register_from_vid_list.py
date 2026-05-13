
from pathlib import Path

from rich import print as rprint

from mtx_qa.custom.robotera.prepare_tasks import find_clips_from_clip_path_list
from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
from mtx_qa.utils.files import find_files
from mtx_qa.vlm.config import ModelID

import json

# 指定输入视频目录 (包含 meta.json 文件)
missing_json = Path("tmp/egohand_20260430_missing_local_paths.json")

with open(missing_json, "r") as f:
    missing_dict: dict = json.load(f)

missing_paths = [Path(p) for p in missing_dict.values()]

rprint(f"从 {missing_json.name} 找到 {len(missing_paths)} 个视频路径")
rprint(missing_paths[:3])

missing_clips = find_clips_from_clip_path_list(missing_paths).unwrap_or([])
rprint(f"从 {missing_json.name} 找到 {len(missing_clips)} 个视频片段信息")
rprint(missing_clips[:3])



# # 获取所有视频片段信息
# clips_list = find_clips_from_vid_root(vid_dir).unwrap_or([])

# file_paths: list[Path] = []
# params_list: list[dict] = []
# for clip in clips_list:
#     file_paths.append(Path(clip.path))
#     params_list.append({
#         # 阶段参数
#         TaskStage.VLM: {
#             "model_id": ModelID.V5090,
#             "num_frames": 5,
#             # "interval_sec": 1,  # 注: num_frames / interval_sec 这两个参数只能二选一
#             "clip_dict": clip.to_dict(),
#         }, 
#     })

# rprint(f"从 {vid_dir.name} 找到 {len(clips_list)} 个视频片段")
# rprint("注册参数: ")
# rprint(params_list[0])


# input("请按回车确认注册到数据库...")

# tm = TaskManager()
# register_id = tm.register_tasks(
#     file_paths=file_paths,
#     task_params_list=params_list, 
#     batch_note="测试0504"
# )

