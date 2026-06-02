
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from rich import print as rprint

from mtx_qa.custom.bridgedp.workers import MetaFilter, VLMCheck, SynaData
from mtx_qa.db.fsm import TaskStateMachine as fsm
from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.db.worker import StageWorker
from mtx_qa.utils.log import logger
from mtx_qa.utils.parallel import parallel_map


def process_tasks_online(worker: StageWorker, max_workers=5, batch_id=None, stop_when_done=True):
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
                cur_stage=worker.stage,
                batch_id=batch_id,
                limit=max_workers+3,  # 限制查询的任务数量, 比 max_workers 大一点点即可
            )
  
            if not waiting_tasks:
                if stop_when_done:
                    end = time.time()
                    elapsed = end - start
                    logger.success(f"批次 {batch_id} 处理完成, 共处理 {totol_tasks_num} 个任务, 耗时: {elapsed:.0f} sec, 速度: {totol_tasks_num / elapsed:.2f} task/sec")
                    break 

                time.sleep(1)  # 无任务时休眠
                print(f"{datetime.now()} 处理完成, 等待补充任务... ")
                continue

            working_tasks = tm.query_working_tasks(
                cur_stage=worker.stage,
                batch_id=batch_id,
            )

            # 消费: 筛选可执行任务并提交
            if len(working_tasks) >= max_workers:
                time.sleep(1)  # 无任务时休眠
                logger.info("暂无新任务, 批次内任务正在处理中... ")
                continue

            else:          # 筛选已提交任务
                waiting_tasks = [task for task in waiting_tasks if task.task_id not in submited_task_ids]

                runable_tasks = waiting_tasks[:max_workers - len(working_tasks)]
                runable_tasks_num = len(runable_tasks)
                logger.warning(f"提交 {len(runable_tasks)} 个任务到线程池, 工作中 {len(working_tasks)}, 剩余 {len(waiting_tasks)} / {totol_tasks_num}")

                for task in runable_tasks:
                    executor.submit(safe_run, *(task, worker))  # 提交任务，非阻塞
                    submited_task_ids.add(task.task_id)
                
                # 确保任务全部注册上
                runable_task_ids = {task.task_id for task in runable_tasks}
                while True:
                    time.sleep(1)
                    has_proc_tasks = tm.query_stage_status(
                        batch_id=batch_id,
                        require={worker.stage: fsm.WORKING | fsm.DONE}, 
                    )
                    # 已注册的任务 = 运行中+已完成 与 runable_tasks 取交集
                    has_proc_task_ids = {task.task_id for task in has_proc_tasks}
                    reg_task_ids = has_proc_task_ids.intersection(runable_task_ids)
                    reg_tasks_num = len(reg_task_ids)

                    logger.warning(f"正在注册任务, 已注册 {reg_tasks_num}")

                    if reg_tasks_num == runable_tasks_num:
                        logger.success(f"已完成注册 {reg_tasks_num} 个任务")
                        break

                # breakpoint()

            # 清空任务列表
            waiting_tasks = []
            working_tasks = []
            runable_tasks = []


def process_tasks_offline(worker: StageWorker, max_workers=5, batch_id=None, stop_when_done=True):

    logger.info(f"启动任务处理线程, 批次ID: {batch_id}")

    start = time.time()  # 开始时间

    totol_tasks_num = len(tm.query_tasks(batch_id))
    # done_tasks_num = len(tm.query_done_tasks(TaskStage.VLM, batch_id))

    submited_task_ids = set()  # 已提交任务集合, 临时用这个防止重复提交

    while True: 

        time.sleep(1)
        
        # 生产：查询可执行任务
        waiting_tasks = tm.query_waiting_tasks(
            cur_stage=worker.stage,
            batch_id=batch_id,
        )

        # 筛选已提交任务
        waiting_tasks = [task for task in waiting_tasks if task.task_id not in submited_task_ids]

        # 筛选可执行任务
        waiting_tasks = [task for task in waiting_tasks if tm.is_runable_tasks(task, worker.stage)]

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

        # 组装任务参数
        args = []
        for task in waiting_tasks:
            submited_task_ids.add(task.task_id)
            args.append((task, worker))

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
    # 定义全局 Pipeline

    # 初始化全局对象
    db_path = "data/db/tasks.db"
    # db_path = "data/db/bakm/b7_260420.db"
    # db_path = "data/db/bakm/b8_260427.db"
    # db_path = "data/db/bakm/b9_260504.db"

    tm = TaskManager(db_path, True)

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
    process_tasks_offline(vlm_check, 36, batch_id)