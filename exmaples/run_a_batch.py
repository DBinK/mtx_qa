
import time

from rich import print as rprint

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.pipeline import Pipeline
from mtx_qa.db.schema import TaskStage
from mtx_qa.db.workers import MetaFilter, StageWorker, VLMCheck

# 定义全局 Pipeline
WORKERS: dict[TaskStage, StageWorker] = {
    TaskStage.META: MetaFilter(),
    TaskStage.VLM: VLMCheck(),
}

# 初始化全局对象
tm = TaskManager()
pipeline = Pipeline(tm, WORKERS)

# batch_id = tm.get_last_batch_id()

# batch_id = 1778141137

batch_id = None  # 当 batch_id 为 None 时，查询所有批次

tm.resume_batch(batch_id)

# tasks = tm.query_tasks(register_id)
# task = tasks[0]
# rprint(task)
    
while True:

    tasks = tm.query_runnable_tasks(
        cur_stage=TaskStage.META,
        batch_id=batch_id,    # 批次ID
    )
    print(f"开始处理 META 阶段任务 {len(tasks)}")

    for task in tasks:
        rprint(f"处理任务 {task.task_id} {task.file_path}")
        pipeline.run(task, TaskStage.META)


    tasks = tm.query_runnable_tasks(
        cur_stage=TaskStage.VLM,
        prev_stage=TaskStage.META,
        batch_id=batch_id,    # 批次ID
    )

    print(f"开始处理 VLM 任务 {len(tasks)}")

    for task in tasks:
        rprint(f"处理任务 {task.task_id} {task.file_path}")
        pipeline.run(task, TaskStage.VLM)

    print("处理完成, 等待补充任务")
    time.sleep(1)
