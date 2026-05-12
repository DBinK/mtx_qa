

import time

from rich import print as rprint
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, MofNCompleteColumn, TimeRemainingColumn

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import BatchTask, TaskStage
from mtx_qa.utils.log import logger


# 初始化全局对象
tm = TaskManager("data/db/tasks.db", False)

# cur_stage = TaskStage.META
cur_stage = TaskStage.VLM

batch_id = None  # 当 batch_id 为 None 时，查询所有批次
# batch_id = tm.get_last_batch_id()
totol_tasks_num = len(tm.query_tasks(batch_id))
start = time.time()  # 开始时间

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
        done_tasks = tm.query_done_tasks(cur_stage, batch_id)
        done_tasks_num = len(done_tasks)

        # 更新进度条到当前已完成数量
        progress.update(task_id, completed=done_tasks_num)

        # 检测是否全部完成
        if done_tasks_num >= totol_tasks_num:
            progress.console.print("✅ 所有任务已完成！")
            progress.console.print(f"总耗时: {time.time() - start:.2f}s")
            break
            
            # progress.console.print("正在处理下一批次任务...")

            # start = time.time()
            # batch_id = tm.get_last_batch_id()
            # totol_tasks_num = len(tm.query_tasks(batch_id))
            # progress.reset(task_id)
            # progress.update(task_id, total=totol_tasks_num, completed=0)

        # 查询可执行任务
        # waiting_tasks = tm.query_waiting_tasks(cur_stage, batch_id=batch_id)
        working_tasks = tm.query_working_tasks(cur_stage, batch_id)
        
        if working_tasks:
            working = working_tasks[0]
            progress.console.print(working)

        time.sleep(1)  # 等待数据库状态刷新

