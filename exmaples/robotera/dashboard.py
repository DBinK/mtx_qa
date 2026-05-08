

import time

from rich import print as rprint
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, MofNCompleteColumn, TimeRemainingColumn

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import BatchTask, TaskStage
from mtx_qa.utils.log import logger


# 初始化全局对象
tm = TaskManager("data/db/tasks.db")

# batch_id = None  # 当 batch_id 为 None 时，查询所有批次
batch_id = tm.get_last_batch_id()


start = time.time()  # 开始时间

totol_tasks_num = len(tm.query_tasks(batch_id))
done_tasks_num = len(tm.query_done_tasks(TaskStage.VLM, batch_id))

with Progress(
    SpinnerColumn(),
    TextColumn("[progress.description]{task.description}"),
    BarColumn(bar_width=None),
    TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
    MofNCompleteColumn(),
    TimeRemainingColumn(compact=False, elapsed_when_finished=True),
) as progress:
    # 添加主任务进度条
    task_id = progress.add_task("VLM 标注进度", total=totol_tasks_num)

    while True:
        done_tasks = tm.query_done_tasks(TaskStage.VLM, batch_id)
        done_tasks_num = len(done_tasks)

        # 更新进度条到当前已完成数量
        progress.update(task_id, completed=done_tasks_num)

        # 若全部完成，退出
        if done_tasks_num >= totol_tasks_num:
            logger.info("✅ 所有任务已完成！")
            break

        # 查询可执行任务
        # waiting_tasks = tm.query_waiting_tasks(TaskStage.VLM, batch_id=batch_id)
        working_tasks = tm.query_working_tasks(TaskStage.VLM, batch_id)
        
        if working_tasks:
            working = working_tasks[0]
            progress.console.print(working)

        time.sleep(1)  # 等待数据库状态刷新

