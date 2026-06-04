

from pathlib import Path

from rich import print as rprint

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
from mtx_qa.media.metadata import FilterRules
from mtx_qa.utils.files import find_files, make_mirror_path
from mtx_qa.vlm.config import ModelID

# 固定字段参数

def create_task_params(save_path: str | Path, mtx_output_format: str = "zip") -> dict[object, object]:
    save_path = Path(save_path)
    return {
        TaskStage.META: FilterRules(
            min_width=720, 
            min_height=720, 
            min_duration=4.5, 
            max_duration=21.5
        ).model_dump(),
        
        # TaskStage.VLM: {
        #     "model_id": ModelID.VLLM,
        #     "max_width": 720,
        #     "num_frames": 5,
        #     # "interval_sec": 1.0,
        # },
        
        TaskStage.MTX: {
            "save_path": save_path.as_posix(),
            "worker": "motionx-fast-worker",
            "params": {"fps": "30", "render_video": "1", "output_format": mtx_output_format},
        },
    }



src_dir = "/data/source/test_n100/"
# src_dir = "/data/source/test_n100/1_Fight2_1148_n51/"
# src_dir = "/data/source/test_n100/1_Fight3_1024_n49/"
mtx_dir = "data/mtx/test_n100/"

mtx_output_format = "zip"  # 设置 motionx 处理输出格式

paths = find_files(src_dir, suffixes=[".mp4", ".avi", ".mov"])

rprint(f"从 {src_dir} 找到 {len(paths)} 个视频, 前三个文件为:")
rprint(paths[:3])

# 从固定字段参数中生成参数列表

args = []
save_paths = []
for path in paths:
    save_path = make_mirror_path(path, src_dir, mtx_dir)
    save_path = save_path.with_suffix(f".{mtx_output_format}")

    # 手动浅拷贝第一层和第二层
    full_task_params = create_task_params(save_path, mtx_output_format)
    
    args.append(full_task_params)
    save_paths.append(save_path.as_posix())


rprint("注册参数: ")
rprint(args[:3])

input("请按回车确认注册到数据库...")

tm = TaskManager(auto_backup = True)
register_id = tm.register_tasks(
    file_paths=paths,
    task_params_list=args, 
    batch_note="mtx"
)

