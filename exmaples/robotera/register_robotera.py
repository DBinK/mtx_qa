
from pathlib import Path

from rich import print as rprint

from mtx_qa.custom.robotera.prepare_tasks import find_clips_from_vid_root
from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
from mtx_qa.utils.files import find_files
from mtx_qa.vlm.config import ModelID

# 指定输入视频目录 (包含 meta.json 文件)
# src_dir = Path("/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202605/")

# vid_root = Path("0501")  # 20436
# vid_root = Path("0502")  # 
# vid_root = Path("0503")  # 10142 个片段
# vid_root = Path("0504")  # 138 个片段
# vid_root = Path("0505")  # 2134 个片段


src_dir = Path("/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/")
# vid_root = Path("0417-0426") 
vid_root = Path("0430") 

vid_dir = src_dir / vid_root

# 获取所有视频片段信息
clips_list = find_clips_from_vid_root(vid_dir).unwrap_or([])

params_list: list[dict] = []
for clip in clips_list:
    params_list.append({
        # 批次参数
        "file_path": clip.path,         # 虽然 clip 已经包含文件路径, VLM Worker 能处理文件了

        # 阶段参数
        TaskStage.VLM: {
            "model_id": ModelID.V5090,
            "num_frames": 5,
            # "interval_sec": 1,  # 注: num_frames / interval_sec 这两个参数只能二选一
            "clip_dict": clip.to_dict(),
        }, 
    })

rprint(f"从 {vid_dir.name} 找到 {len(clips_list)} 个视频片段")
rprint("注册参数: ")
rprint(params_list[0])


input("请按回车确认注册到数据库...")

tm = TaskManager()
register_id = tm.register_tasks(
    task_params_list=params_list, 
    batch_note="测试0504"
)

