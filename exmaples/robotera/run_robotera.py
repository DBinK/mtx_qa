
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


def process_tasks(max_workers=5, batch_id=None, stop_when_done=True):
    with ThreadPoolExecutor(max_workers=max_workers) as executor:

        logger.info(f"启动任务处理线程, 批次ID: {batch_id}")

        start = time.time()  # 开始时间

        totol_tasks_num = len(tm.query_tasks(batch_id))
        # done_tasks_num = len(tm.query_done_tasks(TaskStage.VLM, batch_id))

        submited_task_ids = set()  # 已提交任务集合, 临时用这个防止重复提交

        while True: 

            time.sleep(1)
            
            # 生产：查询可执行任务
            waiting_tasks = tm.query_waiting_tasks(
                cur_stage=TaskStage.VLM,
                batch_id=batch_id,
            )

            waiting_tasks = [task for task in waiting_tasks if task.task_id not in submited_task_ids]

            if not waiting_tasks:

                if stop_when_done:
                    end = time.time()
                    elapsed = end - start
                    logger.success(f"批次 {batch_id} 处理完成, 共处理 {totol_tasks_num} 个任务, 耗时: {elapsed}s")
                    break 

                time.sleep(2)  # 无任务时休眠
                print(f"{datetime.now()} 处理完成, 等待补充任务... ")
                continue

            working_tasks = tm.query_working_tasks(
                cur_stage=TaskStage.VLM,
                batch_id=batch_id,
            )

            if len(working_tasks) >= max_workers:
                time.sleep(2)  # 无任务时休眠
                logger.info("暂无新任务, 批次内任务正在处理中... ")
                continue

            else:
                runable_tasks = waiting_tasks[:max_workers - len(working_tasks)]
                logger.warning(f"提交 {len(runable_tasks)} 个任务到线程池, 剩余 {len(waiting_tasks)} / {totol_tasks_num}")

                for task in runable_tasks:
                    executor.submit(safe_run, task)  # 提交任务，非阻塞
                    submited_task_ids.add(task.task_id)
                
                time.sleep(2)

            # 清空任务列表
            waiting_tasks = []
            working_tasks = []
            runable_tasks = []


def safe_run(task: BatchTask):
    """包裹一层用于捕获线程内的异常"""
    try:
        # logger.info(f"开始处理: {Path(task.file_path).name}")
        vlm_label.run(task)
    except Exception as e:
        logger.error(f"{task.task_id} {Path(task.file_path).name} failed: {e}")
    finally:
        # 仅用于调试查看连接数
        # rprint(tm.db.engine.pool.status()) 
        pass

if __name__ == "__main__":
    # 初始化全局对象
    tm = TaskManager("data/db/tasks.db")

    vlm_label = VLMLabel()

    # batch_id = None  # 当 batch_id 为 None 时，查询所有批次
    batch_id = tm.get_last_batch_id()
    # batch_id = 1778141137


    tm.resume_batch(
        batch_id=batch_id,    # 批次ID
        resume_failed=True,   # 重新处理失败的
        # resume_canceled=True  # 恢复取消的
    )

    # tasks = tm.query_tasks(register_id)
    # task = tasks[0]
    # rprint(task)

    process_tasks(120, batch_id)
    # process_tasks(16, batch_id)