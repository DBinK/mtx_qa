
import time

from rich import print as rprint

from mtx_qa.media.metadata import FilterRules
from mtx_qa.utils.files import find_files

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage, TaskStatus
from mtx_qa.vlm.config import ModelID

from mtx_qa.db.fsm import TaskStateMachine as fsm
from mtx_qa.db.pipeline import Pipeline

from mtx_qa.utils.parallel import parallel_map

tm = TaskManager()
pipeline = Pipeline()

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


register_id = tm.get_last_batch_id()
assert register_id is not None 

# src_dir = "/data/source/test_n100/1_Fight2_1148_n51/"
# # src_dir = "/data/source/test_n100/1_Fight3_1024_n49/"

# paths = find_files(src_dir, suffixes=[".mp4", ".avi", ".mov"])
# rprint(paths[:3])

# register_id = tm.register_batch(
#     file_paths=paths, 
#     task_params=task_params, 
#     batch_note="测试任务"
# )

tm.resume_batch(register_id)


    # tasks = tm.query_tasks(register_id)
    # task = tasks[0]
    # rprint(task)
    # tm.update_task(task, TaskStatus.CANCELED, TaskStage.VLM, unsafe=True)

    # rprint(task)
    # breakpoi
    
while True:

    tasks = tm.query_runnable_tasks(
        cur_stage=TaskStage.META,
        batch_id=register_id,    # 批次ID
    )
    print(f"开始处理 META 阶段任务 {len(tasks)}")

    for task in tasks:
        rprint(f"处理任务 {task.task_id} {task.file_path}")
        pipeline.run(task, TaskStage.META)
        rprint(task.task_id, task.stage_status)


    tasks = tm.query_runnable_tasks(
        cur_stage=TaskStage.VLM,
        prev_stage=TaskStage.META,
        batch_id=register_id,    # 批次ID
    )

    print(f"开始处理 VLM 任务 {len(tasks)}")

    for task in tasks:
        rprint(f"处理任务 {task.task_id} {task.file_path}")
        pipeline.run(task, TaskStage.VLM)
        rprint(task.task_id, task.stage_status)

    print("处理完成")
    time.sleep(1)
