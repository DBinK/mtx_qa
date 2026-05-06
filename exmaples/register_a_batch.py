
from rich import print as rprint

from mtx_qa.media.metadata import FilterRules
from mtx_qa.utils.files import find_files

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
from mtx_qa.vlm.config import ModelID


tm = TaskManager()


task_params = {
    
    TaskStage.META: FilterRules(
        min_width=720, 
        min_height=720, 
        # min_width=320, 
        # min_height=320, 
        min_duration=4.5, 
        max_duration=21.5
    ).model_dump(),

    TaskStage.VLM: {
        "model_id": ModelID.ALIYUN,
        "max_width": 720,
        "num_frames": 5,
        # "interval_sec": 1.0,
    },
}

src_dir = "/data/source/test_n100/1_Fight2_1148_n51/"
# src_dir = "/data/source/test_n100/1_Fight3_1024_n49/"

paths = find_files(src_dir, suffixes=[".mp4", ".avi", ".mov"])
rprint(paths[:3])

register_id = tm.register_batch(
    file_paths=paths, 
    task_params=task_params, 
    batch_note="测试任务"
)
