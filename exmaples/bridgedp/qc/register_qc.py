
from rich import print as rprint

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
from mtx_qa.media.metadata import FilterRules
from mtx_qa.utils.files import find_files
from mtx_qa.vlm.config import ModelID

task_params = {
    
    TaskStage.META: FilterRules(
        min_width=720, 
        min_height=720, 
        min_duration=4.5, 
        max_duration=21.5
    ).model_dump(),

    TaskStage.VLM: {
        "model_id": ModelID.V5090,
        "max_width": 720,
        "num_frames": 5,
        # "interval_sec": 1.0,
    },
}


# src_dir = "/data/source/test_n100/"
# src_dir = "/data/source/test_n100/1_Fight2_1148_n51/"
# src_dir = "/data/source/test_n100/1_Fight3_1024_n49/"

# src_dir = "/data/source/yubobang/b6_260413/zhiti_6"
# src_dir = "/data/source/yubobang/b7_260420/daodi_7/"
# src_dir = "/data/source/yubobang/b7_260420/"
# src_dir = "/data/source/yubobang/b8_260427/"
# src_dir = "/data/source/yubobang/b9_260504/"
# src_dir = "/data/source/yubobang/b10_260511/"
# src_dir = "/data/source/yubobang/b0_260302/"
# src_dir = "/data/source/yubobang/b12_260525/"
src_dir = "/data/source/yubobang/b13_260601/"

paths = find_files(src_dir, suffixes=[".mp4", ".avi", ".mov"])

rprint(f"从 {src_dir} 找到 {len(paths)} 个视频, 前三个文件为:")
rprint(paths[:3])

rprint("注册参数: ")
rprint(task_params)

input("请按回车确认注册到数据库...")

tm = TaskManager(auto_backup = True)
register_id = tm.register_batch(
    file_paths=paths, 
    task_params=task_params, 
    # batch_note="b8_260427"
)

