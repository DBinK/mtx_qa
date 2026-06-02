
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from rich import print as rprint
from rich.console import Console
from codetiming import Timer

from mtx_qa.custom.robotera.workers import VLMLabel
from mtx_qa.db.fsm import TaskStateMachine as fsm
from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.db.worker import StageWorker
from mtx_qa.utils.log import logger
from mtx_qa.utils.parallel import parallel_map

con = Console()
cprint = con.print

def process_tasks_offline(worker: StageWorker, max_workers=5, batch_id=None, stop_when_done=True):

    logger.info(f"启动任务处理线程, 批次ID: {batch_id}")

    start = time.time()  # 开始时间
    
    with Timer(text="查询总任务数量用时: {:0.2f} sec", logger=cprint):
        # totol_tasks_num  = tm.count_tasks(batch_id)
        # totol_tasks_num = len(tm.query_tasks(batch_id))
        totol_tasks_num = 389060
        print(f"任务总量: {totol_tasks_num}")
        
    submited_task_ids = set()  # 已提交任务集合, 临时用这个防止重复提交
    
    # breakpoint()

    while True: 

        time.sleep(1)
        
        # 生产：查询可执行任务
        with Timer(text="查询可执行任务用时: {:0.2f} sec", logger=cprint):
            waiting_tasks = tm.query_waiting_tasks(
                cur_stage=worker.stage,
                batch_id=batch_id,
                limit=max_workers+3,  # 限制查询的任务数量, 比 max_workers 大一点点即可
            )
            rprint(f"查询可执行任务 - {len(waiting_tasks)}")


        with Timer(text="筛选掉已提交 & 筛选出可执行 用时: {:0.2f} sec", logger=cprint):
            # 筛选已提交任务
            waiting_tasks = [task for task in waiting_tasks if task.task_id not in submited_task_ids]
            rprint(f"筛选掉已提交任务 - {len(waiting_tasks)}")
            
            # 筛选可执行任务
            waiting_tasks = [task for task in waiting_tasks if tm.is_runable_tasks(task, worker.stage)]
            rprint(f"筛选出可执行任务 - {len(waiting_tasks)}")

        # 检查
        if not waiting_tasks:
            if stop_when_done:
                end = time.time()
                elapsed = end - start
                logger.success(f"批次 {batch_id} 处理完成, 共处理 {totol_tasks_num} 个任务, 耗时: {elapsed:.0f} sec, 速度: {totol_tasks_num / elapsed:.2f} task/sec")
                break 

            time.sleep(1)  # 无任务时休眠
            print(f"{datetime.now()} 处理完成, 等待补充任务... ")
            continue

        # breakpoint()
        
        # 组装任务参数
        args = []
        for task in waiting_tasks:
            submited_task_ids.add(task.task_id)
            args.append((task, worker))
        rprint(f"提交 {len(args)} 个任务到并发器")
        
        with Timer(text="处理完一小批次 用时: {:0.2f} sec", logger=cprint):
            parallel_map(
                safe_run,
                args,
                max_workers,
                use_process=False,
                show_progress=True,
            )
            
            
def safe_run(task: BatchTask, worker: StageWorker):
    """包裹一层用于捕获线程内的异常"""
    try:
        # logger.info(f"开始处理: {Path(task.file_path).name}")
        worker.run(task)
    except Exception as e:
        logger.error(f"{task.task_id} {Path(task.file_path).name} failed: {e}")
    finally:
        # 仅用于调试查看连接数
        # rprint(tm.db.engine.pool.status()) 
        pass


if __name__ == "__main__":
    # 初始化全局对象
    # db_path="data/db/tasks.db"
    # db_path="data/db/robotera/0417-0426.db"
    # db_path="data/db/robotera/0501.db"
    # db_path="data/db/robotera/0502.db"
    # db_path="data/db/robotera/0503.db"
    # db_path="./data/db/tasks.jim_n13.db"
    
    db_path="/data/clk/mtx_db/tasks.db"
    
    tm = TaskManager(db_path, False)
    # tm = TaskManager(db_path, True)

    vlm_label = VLMLabel(tm, TaskStage.VLM)

    batch_id = None  # 当 batch_id 为 None 时，查询所有批次
    # batch_id = tm.get_last_batch_id()
    # batch_id = 1778141137

    
    with Timer(text="恢复任务用时: {:0.2f} sec", logger=cprint):
        tm.resume_batch(
            batch_id=batch_id,    # 批次ID
            resume_failed=True,   # 重新处理失败的
            # resume_canceled=True  # 恢复取消的
        )

    # tasks = tm.query_tasks(register_id)
    # task = tasks[0]
    # rprint(task)

    process_tasks_offline(vlm_label, 120, batch_id, False)
    
    