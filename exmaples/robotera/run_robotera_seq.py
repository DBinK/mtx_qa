
from pathlib import Path
from datetime import datetime
import time

from rich import print as rprint

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage

from mtx_qa.custom.robotera.workers import VLMLabel

# 初始化全局对象
# tm = TaskManager()

tm = TaskManager("data/db/tasks.db")

vlm_label = VLMLabel()

batch_id = tm.get_last_batch_id()

# batch_id = 1778141137

# batch_id = None  # 当 batch_id 为 None 时，查询所有批次

# tm.resume_batch(batch_id)

tasks = tm.query_runnable_tasks(
    cur_stage=TaskStage.VLM,
    batch_id=batch_id,    # 批次ID
)

rprint(tasks)
rprint(len(tasks))

# # tasks = tm.query_tasks(register_id)
# task = tasks[0]
# rprint(task)

breakpoint()
    
while True:

    tasks = tm.query_runnable_tasks(
        cur_stage=TaskStage.VLM,
        batch_id=batch_id,    # 批次ID
    )
    
    print(f"开始处理 {len(tasks)} 个 VLM 任务")

    for task in tasks:
        rprint(f"处理 {task.stage} 任务 {task.task_id} '{Path(task.file_path).name}'") 
        vlm_label.run(task)

    print(f"{datetime.now()} 处理完成, 等待补充任务... ")
    time.sleep(1)
