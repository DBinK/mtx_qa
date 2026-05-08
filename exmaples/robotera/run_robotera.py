
from pathlib import Path
from datetime import datetime
import time
from concurrent.futures import ThreadPoolExecutor

from rich import print as rprint

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import BatchTask, TaskStage
from mtx_qa.custom.robotera.workers import VLMLabel
from mtx_qa.utils.log import logger


def process_tasks(max_workers=5, batch_id=None):
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        logger.info(f"启动任务处理线程, 批次ID: {batch_id}")

        while True: 
            # 生产：查询可执行任务
            tasks = tm.query_runnable_tasks(
                cur_stage=TaskStage.VLM,
                batch_id=batch_id,
            )

            if not tasks:
                time.sleep(2)  # 无任务时休眠
                print(f"{datetime.now()} 处理完成, 等待补充任务... ")
                continue

            logger.info(f"发现 {len(tasks)} 个新任务")

            for task in tasks:   # 消费：动态提交到线程池
                executor.submit(safe_run, task)  # 提交任务，非阻塞

            tasks = [] # 清空任务列表
            time.sleep(1)

def safe_run(task: BatchTask):
    """包裹一层用于捕获线程内的异常"""
    try:
        rprint(f"正在处理: [cyan]{Path(task.file_path).name}[/cyan]")
        vlm_label.run(task)
    except Exception as e:
        logger.error(f"Task {task.task_id} failed: {e}")


if __name__ == "__main__":
    # 初始化全局对象
    tm = TaskManager("data/db/tasks.db")

    vlm_label = VLMLabel()

    batch_id = None  # 当 batch_id 为 None 时，查询所有批次
    # batch_id = tm.get_last_batch_id()
    # batch_id = 1778141137


    tm.resume_batch(
        batch_id=batch_id,    # 批次ID
        resume_failed=True,   # 重新处理失败的
        # resume_canceled=True  # 恢复取消的
    )

    # tasks = tm.query_tasks(register_id)
    # task = tasks[0]
    # rprint(task)

    process_tasks(16, batch_id)