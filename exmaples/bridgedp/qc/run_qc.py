
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from rich import print as rprint
from rich.console import Console
from codetiming import Timer

from mtx_qa.custom.bridgedp.workers import MetaFilter, VLMCheck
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
    submited_task_ids = set()  # 已提交任务集合, 临时用这个防止重复提交
    
    with Timer(text="查询总任务数量用时: {:0.2f} sec", logger=cprint):
        totol_tasks_num  = tm.count_tasks(batch_id)
        print(f"任务总量: {totol_tasks_num}")
        
    # 检测第一任务是否拥有上一阶段
    ret = tm.get_a_task_by_batch_id(batch_id)
    if ret.is_err():
        logger.error(ret.unwrap_err())
        return
    prev_stage = tm.get_prev_stage(ret.unwrap(), worker.stage)
        
    # breakpoint()

    while True: 

        time.sleep(0.5)
        
        # 生产：查询可执行任务
        with Timer(text="查询可执行任务用时: {:0.2f} sec", logger=cprint):
            waiting_tasks = tm.query_waiting_tasks(
                cur_stage=worker.stage,
                prev_stage=prev_stage,
                batch_id=batch_id,
                limit=500,  # 限制查询的任务数量, 比 max_workers 大一点点即可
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
        
        submited_task_ids = set()  # 清空
            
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
    # 定义全局 Pipeline

    # 初始化全局对象
    db_path = "data/db/tasks.db"
    # db_path = "data/db/bakm/b7_260420.db"
    # db_path = "data/db/bakm/b8_260427.db"
    # db_path = "data/db/bakm/b9_260504.db"

    tm = TaskManager(db_path, True, 100, 1)

    meta_filter = MetaFilter(tm, TaskStage.META)
    vlm_check = VLMCheck(tm, TaskStage.VLM)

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

    # process_tasks(meta_filter, 160, batch_id)
    # process_tasks(vlm_check, 16, batch_id)

    process_tasks_offline(meta_filter, 16, batch_id)
    process_tasks_offline(vlm_check, 32, batch_id)