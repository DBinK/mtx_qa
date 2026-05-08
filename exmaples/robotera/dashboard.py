
from pathlib import Path
from datetime import datetime
import time
from concurrent.futures import ThreadPoolExecutor
from codetiming import Timer

from rich import print as rprint
from rich.progress import Progress

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import BatchTask, TaskStage
from mtx_qa.custom.robotera.workers import VLMLabel
from mtx_qa.utils.log import logger


# 初始化全局对象
tm = TaskManager("data/db/tasks.db")

# batch_id = None  # 当 batch_id 为 None 时，查询所有批次
batch_id = tm.get_last_batch_id()



start = time.time()  # 开始时间

totol_tasks_num = len(tm.query_tasks(batch_id))
done_tasks_num = len(tm.query_done_tasks(TaskStage.VLM, batch_id))

while True: 
    # 生产：查询可执行任务
    waiting_tasks = tm.query_waiting_tasks(
        cur_stage=TaskStage.VLM,
        batch_id=batch_id,
    )

    working_tasks = tm.query_working_tasks(
        cur_stage=TaskStage.VLM,
        batch_id=batch_id,
    )

    done_tasks = tm.query_done_tasks(
        cur_stage=TaskStage.VLM,
        batch_id=batch_id,
    )

    logger.warning(f"提交 {len(runable_tasks)} 个任务到线程池, 剩余 {len(waiting_tasks)} / {totol_tasks_num}")
    
    time.sleep(3)  # 等待数据库写入状态, 不然查询到的任务会重复, 等待更好的解决办法

    # 清空任务列表
    waiting_tasks = []
    working_tasks = []
    runable_tasks = []

    time.sleep(1)

