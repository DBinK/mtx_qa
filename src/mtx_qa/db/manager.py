
import json
import threading
import time
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue

from nonone import Result, err, ok
from rich.progress import track
from rich import print as rprint
from sqlmodel import Session, col, desc, func, select

from mtx_qa.db.engine import Database
from mtx_qa.db.fsm import TaskStateMachine as fsm
from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.utils.log import logger


class TaskManager:
    def __init__(self, db_path: str | Path = "./data/db/tasks.db", auto_backup: bool = True, batch_threshold: int = 50, batch_interval: float = 1.0) -> None:
        """初始化 TaskManager，持有 Database 实例以支持并发 Session"""
        self.db = Database(Path(db_path), auto_backup)
        
        # 批量写入配置
        self.batch_threshold = batch_threshold  # 积压任务数量阈值
        self.batch_interval = batch_interval    # 最大提交间隔（秒）
        
        # 优化：队列里只存纯数据字典，不存 ORM 对象
        self.write_queue: Queue[dict] = Queue()
        self._stop_event = threading.Event()
        
        self._last_commit_time = time.time()
        self._consumer_thread = threading.Thread(target=self._batch_commit_consumer, daemon=True)
        self._consumer_thread.start()
        
        logger.info(f"TaskManager 初始化完成，批量写入配置: 阈值={batch_threshold}, 间隔={batch_interval}s")

    def _batch_commit_consumer(self) -> None:
        """批量提交消费者线程"""
        pending_updates: list[dict] = []
        
        while not self._stop_event.is_set() or not self.write_queue.empty():
            try:
                # 阻塞从队列拿数据，最多等 0.1 秒
                try:
                    update_data = self.write_queue.get(timeout=0.1)
                    pending_updates.append(update_data)
                    self.write_queue.task_done()
                except Empty:
                    pass
                
                # 触发提交的两个条件：数量够了，或者时间到了
                time_passed = time.time() - self._last_commit_time
                if pending_updates:
                    if len(pending_updates) >= self.batch_threshold or time_passed >= self.batch_interval:
                        self._compress_and_execute(pending_updates)
                        pending_updates.clear()
                        self._last_commit_time = time.time()
                        
            except KeyboardInterrupt:
                logger.warning("检测到手动终止信号, 安全释放资源")
                if pending_updates:
                    self._compress_and_execute(pending_updates)
                self.shutdown()
                break
            except Exception as e:
                logger.error(f"批量提交消费者异常: {e}")
                
        # 线程退出前，最后清空一次残留
        if pending_updates:
            self._compress_and_execute(pending_updates)
        logger.info("批量提交消费者线程已停止")

    def _compress_and_execute(self, updates_to_commit: list[dict]) -> None:
        """执行批量提交，增加了单条指令隔离、状态幂等和死循环防护"""
        if not updates_to_commit:
            return

        # 1. 按 task_id 聚合更新流，保持时序
        merged_updates: dict[object, list[dict]] = {}
        for info in updates_to_commit:
            merged_updates.setdefault(info["task_id"], []).append(info)

        failed_infos: list[dict] = []

        with self.db.session() as session:
            for task_id, infos in merged_updates.items():
                task = session.get(BatchTask, task_id)
                if not task:
                    logger.warning(f"异步更新失败：任务 ID {task_id} 在数据库中不存在")
                    continue

                # 2. 逐条应用变更，使用嵌套的 savepoint 隔离异常
                for info in infos:
                    # 如果目标状态和当前状态已经一致，直接跳过，防止触发 FSM 报相同状态转换错
                    if info.get('status') is not None and task.status == info['status']:
                        # 仅应用除了状态以外的其他更新
                        if info.get('stage') is not None:
                            task.stage = info['stage']
                        if info.get('results') is not None:
                            task.results = {**(task.results or {}), task.stage.value: info['results']}
                        if info.get('errors') is not None:
                            task.errors = {**(task.errors or {}), task.stage.value: info['errors']}
                        continue

                    try:
                        # 使用 SQLModel/SQLAlchemy 的 begin_nested() 开启嵌套事务(Savepoint)
                        with session.begin_nested():
                            # 应用阶段更新
                            if info.get('stage') is not None:
                                task.stage = info['stage']
                            
                            # 应用状态转换
                            if info.get('status') is not None:
                                if info.get('unsafe', False):
                                    fsm.unsafe_trans(task, info['status'])
                                else:
                                    fsm.trans(task, info['status'])
                            
                            # 应用结果更新
                            if info.get('results') is not None:
                                task.results = {**(task.results or {}), task.stage.value: info['results']}
                            
                            # 应用错误更新
                            if info.get('errors') is not None:
                                task.errors = {**(task.errors or {}), task.stage.value: info['errors']}
                                
                    except Exception as entry_err:
                        # 单条状态转换失败，只回滚这一个 savepoint，不影响其他任务
                        logger.error(f"任务 {task_id} 状态机转换失败 ({task.status} -> {info.get('status')}): {entry_err}")
                        # 属于逻辑错误(毒丸)，不要丢回队列重试，直接记录或放弃
                        continue

            try:
                session.commit()
                logger.info(f"批量异步提交完成: 成功处理 {len(updates_to_commit)} 条变更指令")
            except Exception as db_err:
                logger.error(f"数据库整体提交失败（如硬件、锁问题）: {db_err}")
                # 只有整批提交失败（通常是 DB 级别错误）才考虑安全重试
                for info in updates_to_commit:
                    self.write_queue.put(info)  

    def trans_status(self, task: BatchTask, status: TaskStatus, persist: bool = True) -> None:
        """执行状态转换（改写为异步内存解耦版本）"""
        # 1. 内存中先行修改，保障上层调用链后续逻辑读取状态一致
        fsm.trans(task, status)
        
        # 2. 扔入纯数据结构到写队列
        self.write_queue.put({
            'task_id': task.task_id,
            'status': status,
            'unsafe': False,
        })

    def update_task(
        self,
        task: BatchTask,
        status: TaskStatus | None = None,
        stage: TaskStage | None = None,
        *,
        results: dict | None = None,
        errors: dict | None = None,
        persist: bool = True,  # 无用参数, 保留向前兼容
        unsafe: bool = False,
        refresh: bool = True,  # 无用参数, 保留向前兼容
    ) -> None:
        """更新任务状态并提交到批量写入队列（纯数据异步解耦版本）"""
        # 1. 内存无感同步修改
        if stage is not None:
            task.stage = stage
        if status is not None:
            if unsafe:
                fsm.unsafe_trans(task, status)
            else:
                fsm.trans(task, status)
        if results is not None:
            if task.results is None:
                task.results = {}
            task.results[task.stage.value] = results
        if errors is not None:
            if task.errors is None:
                task.errors = {}
            task.errors[task.stage.value] = errors

        # 2. 扔入队列，瞬间返回
        self.write_queue.put({
            'task_id': task.task_id,
            'status': status,
            'stage': stage,
            'results': results,
            'errors': errors,
            'unsafe': unsafe,
        })

    def shutdown(self) -> None:
        """关闭 TaskManager，停止消费者线程"""
        self._stop_event.set()
        if self._consumer_thread.is_alive():
            self._consumer_thread.join(timeout=5.0)
        logger.info("TaskManager 已关闭")

    def register_batch(
        self,
        file_paths: list[Path],
        task_params: dict[TaskStage, dict],
        batch_note: str | None = None,
        pipe_ver: str | None = None,
    ) -> int:
        """
        注册一个新批次, 每个任务拥有相同的 task_params 配置
        
        Args:
            file_paths: 列表，每个元素为文件路径
            task_params: 任务参数字典
            batch_note: 批次备注
            pipe_ver: 流水线版本号
        
        Returns:
            batch_id: 批次 ID（Unix 时间戳）
        """
        batch_id = int(time.time())
        tasks = [
            BatchTask(
                batch_id=batch_id,
                batch_note=batch_note,
                file_path=path.as_posix(),
                task_params=task_params, # type: ignore
                pipe_ver=pipe_ver or "",
                stage=TaskStage(list(task_params.keys())[0]),
                status=TaskStatus.PENDING,
                stage_status={stage: TaskStatus.PENDING.value for stage in task_params.keys()}
            ) for path in file_paths
        ]

        with self.db.session() as session:
            session.add_all(tasks)
            session.commit()
            
        logger.info(f"成功注册批次 {batch_id}, 共包含 {len(tasks)} 个任务")
        return batch_id

    def register_tasks(
        self,
        file_paths: list[Path],
        task_params_list: list[dict],
        batch_note: str | None = None,
        pipe_ver: str | None = None,
    ) -> int:
        """
        注册一个新批次，每个任务可拥有独立的 task_params 配置
        
        Args:
            file_task_pairs: 列表，每个元素为 (文件路径, 该任务的阶段参数字典)
            batch_note: 批次备注
            pipe_ver: 流水线版本号
        
        Returns:
            batch_id: 批次 ID（Unix 时间戳）
        """
        if not task_params_list:
            raise ValueError("task_params_list 不能为空")

        batch_id = int(time.time())
        tasks = [
            BatchTask(
                batch_id=batch_id,
                batch_note=batch_note,
                file_path=path.as_posix(),
                task_params=params,
                pipe_ver=pipe_ver or "",
                stage=TaskStage(list(params.keys())[0]),
                status=TaskStatus.PENDING,
                stage_status={stage: TaskStatus.PENDING.value for stage in params.keys()}
            ) for path, params in track(zip(file_paths, task_params_list), "装填 BatchTask 对象...", total=len(task_params_list))
        ]

        batch_size = 5000
        total_saved = 0
        
        with self.db.session() as session:
            for i in track(range(0, len(tasks), batch_size), "注册中..."):
                batch_tasks = tasks[i:i + batch_size]
                session.add_all(batch_tasks)
                session.commit()
                total_saved += len(batch_tasks)
                logger.info(f"已提交 {total_saved}/{len(tasks)} 条记录")
            
        logger.info(f"成功注册批次 {batch_id}, 共包含 {len(tasks)} 个独立参数任务")
        return batch_id
    
    
    def list_batche_id(self) -> list[int]:
        """ 获取所有批次 ID """
        with self.db.session() as session:
            statement = select(BatchTask.batch_id).distinct()
            return list(session.exec(statement).all())

    def get_last_batch_id(self) -> int | None:
        """ 获取最新批次 ID """
        with self.db.session() as session:
            statement = select(BatchTask.batch_id).order_by(desc(BatchTask.batch_id)).limit(1)
            return session.exec(statement).first()

    def get_task_by_task_id(self, task_id: int) -> Result[BatchTask, str]:
        """ 通过 task_id 获取单个任务 """
        with self.db.session() as session:
            statement = select(BatchTask).where(BatchTask.task_id == task_id)
            task = session.exec(statement).first()
            return ok(task) if task else err("任务不存在")
    
    def get_a_task_by_batch_id(self, batch_id: int | None) -> Result[BatchTask, str]:
        """ 通过 batch_id 获取第一个任务；若 batch_id 为 None，则按 task_id 排序返回第一个可用任务 """
        with self.db.session() as session:
            if batch_id is None:
                statement = select(BatchTask).order_by(desc(BatchTask.task_id)).limit(1)
            else:
                statement = select(BatchTask).where(BatchTask.batch_id == batch_id).limit(1)
            task = session.exec(statement).first()
            return ok(task) if task else err("任务不存在")
        
    def reset_a_task(self, task: BatchTask, stage: TaskStage| None = None):
        """重置任务状态"""
        task.updated_at = datetime.now()
        task.started_at = None
        task.ended_at = None
        task.retries = 0
        task.debug_msg = ""

        if stage is None:
            task_stages = list(task.stage_status.keys())
            task.stage = TaskStage(task_stages[0])       # 重置到第一阶段
            task.status = TaskStatus.PENDING  # 重置为 PENDING
            task.stage_status = {stage: TaskStatus.PENDING for stage in task_stages}
            task.results = {}  # 清空结果
            task.errors = {}   # 清空错误信息
            self.update_task(task, unsafe=True)
        else:
            task.stage = stage
            task.status = TaskStatus.PENDING
            task.stage_status.update({stage: TaskStatus.PENDING})
            task.results.pop(stage, None) 
            task.errors.pop(stage, None) 
            self.update_task(task, unsafe=True)
            
    def get_prev_stage(self, task: BatchTask, stage: TaskStage) -> TaskStage | None:
        """获取指定 stage 的前一阶段，若已是第一阶段则返回 None"""
        task_stages = list(task.task_params.keys())
        idx = task_stages.index(stage) if stage in task_stages else -1
        return TaskStage(task_stages[idx - 1]) if idx > 0 else None
    
    def is_runable_tasks(self, task: BatchTask, stage: TaskStage):
        """检查任务在某一阶段是否可运行"""
        
        # 如果任务状态不是等待中, 则不能运行
        if task.stage_status[stage] not in fsm.WAITING:
            # print(f"任务 {task.task_id} 状态不是等待中, 不能运行")
            return False

        # 如果任务正在等待, 且在第一个阶段， 则可以运行
        task_stages = list(task.stage_status.keys())
        if stage == task_stages[0]:
            return True
        
        # 如果任务正在等待, 且不在第一阶段, 则需要检查前一阶段是否完成
        prev_stage = task_stages[task_stages.index(stage) - 1]

        if task.stage_status[prev_stage] == TaskStatus.SUCCESS:
            return True
        else:
            # print(f"任务 {task.task_id} 前一阶段 {prev_stage} 状态不是成功, 不能运行")
            return False
        
    def count_tasks(
        self,
        batch_id: int | None = None,
        stage: Iterable[TaskStage] | None = None,
        status: Iterable[TaskStatus] | None = None,
    ) -> int:
        """
        统计满足条件的任务数量。
        - 若 stage 为 None 且 status 为 None，直接查询批次总任务数
        - 若 stage 为 None 但 status 非空，则抛出异常
        - 若 stage 非空，表示查询该阶段所有任务（只要 stage_status 包含该阶段）
        - 若 status 非空，则要求该阶段的状态属于给定集合
        """
        with self.db.session() as session:
            # 如果 stage 和 status 都为 None，直接查询总量
            if stage is None and status is None:
                statement = select(func.count()).select_from(BatchTask)
                if batch_id is not None:
                    statement = statement.where(BatchTask.batch_id == batch_id)
                return session.exec(statement).one()
            
            # 如果 stage 为 None 但 status 非空，抛出异常
            if stage is None:
                raise ValueError("必须指定 stage 以查询 stage_status")

            statement = select(BatchTask)
            if batch_id is not None:
                statement = statement.where(BatchTask.batch_id == batch_id)

            for s in stage:
                if status is None:
                    # 检查 stage_status 是否包含该阶段（即 key 存在）
                    statement = statement.where(
                        func.json_type(BatchTask.stage_status, "$." + s.value).is_not(None)
                    )  # SQLite 中可用 json_type 判断 key 是否存在
                else:
                    # 要求该阶段的状态值在指定集合中
                    statement = statement.where(
                        col(BatchTask.stage_status)
                        .op("->>")(s.value)
                        .in_([st.value for st in status])
                    )

            count_statement = select(func.count()).select_from(statement.subquery())
            return session.exec(count_statement).one()
    
    def get_stage_summary(
        self,
        batch_id: int | None = None,
        stages: Iterable[TaskStage] | None = None,
        with_params: bool = False, 
    ) -> dict:
        """
        获取批次的运行统计信息 (总数, 已处理, 处理中、成功、失败、取消)
        """
        summary = {}

        stages = stages or TaskStage  # 如果 stages 为空，则默认查询所有阶段
        for stage in stages:
            # 统计各阶段运行信息
            totol = self.count_tasks(batch_id, {stage})
            done = self.count_tasks(batch_id, {stage}, status=fsm.DONE)
            waiting = self.count_tasks(batch_id, {stage}, status=fsm.WAITING)
            working = self.count_tasks(batch_id, {stage}, status=fsm.WORKING)
            sussess = self.count_tasks(batch_id, {stage}, status=[TaskStatus.SUCCESS])
            failed = self.count_tasks(batch_id, {stage}, status=[TaskStatus.FAILED])
            cancelled = self.count_tasks(batch_id, {stage}, status=[TaskStatus.CANCELED])
            
            # 组装
            summary[stage] = {
                "batch_id": batch_id if batch_id is not None else "全部批次",
                "total": totol,
                "done": done,
                "waiting": waiting,
                "working": working,
                "success": sussess,
                "failed": failed,
                "cancelled": cancelled,
                # "task_params": {},
            }

            # 如果需要，则获取任务参数
            if batch_id is not None and with_params:
                ret = self.get_a_task_by_batch_id(batch_id) 
                if ret.is_ok():
                    task_params = ret.unwrap().task_params
                    summary[stage]["task_params"] = task_params
            
        return summary

    def query_tasks(
        self,
        batch_id: int | None = None,
        stage: Iterable[TaskStage] | None = None,
        status: Iterable[TaskStatus] | None = None,
    ) -> list[BatchTask]:
        """
        查询任务列表
        """
        with self.db.session() as session:
            statement = select(BatchTask)
            if batch_id is not None:
                statement = statement.where(BatchTask.batch_id == batch_id)
            if stage:
                statement = statement.where(col(BatchTask.stage).in_(stage))
            if status:
                statement = statement.where(col(BatchTask.status).in_(status))
            
            return list(session.exec(statement).all())
        
    def query_stage_status(
        self,
        require: dict[TaskStage, set[TaskStatus]],
        batch_id: int | None = None,
        limit: int | None = None,
    ) -> list[BatchTask]:
        """
        查询满足阶段状态条件的任务列表，默认按 task_id 升序排列
        """
        with self.db.session() as session:  #  按 task_id 升序
            statement = select(BatchTask).order_by(col(BatchTask.task_id))
            if batch_id is not None:
                statement = statement.where(BatchTask.batch_id == batch_id)

            for stage, statuses in require.items():
                # 使用 op("->>") 处理 SQLite 中的 JSON 路径查询
                statement = statement.where(
                    col(BatchTask.stage_status)
                    .op("->>")(stage.value)
                    .in_([s.value for s in statuses])
                )

            if limit is not None:
                statement = statement.limit(limit)

            tasks = list(session.exec(statement).all())
            
            # 关键修复：在 Session 关闭前，强制加载所有字段并 expunge 对象
            for task in tasks:
                # 方法1：通过 model_dump() 触发所有字段加载
                _ = task.model_dump()
                # rprint(task_info)
                
                # 方法2（备选）：遍历所有列属性
                # from sqlalchemy import inspect
                # for column in inspect(BatchTask).mapper.column_attrs:
                #     getattr(task, column.key)
                
                # 从 session 中分离对象
                session.expunge(task)

            return tasks

    def query_waiting_tasks(
        self,
        cur_stage: TaskStage,
        prev_stage: TaskStage | None = None,
        batch_id: int | None = None,
        limit: int | None = None,
    ) -> list[BatchTask]:
        """
        查询可运行的任务
        """
        # 定义当前阶段必须是 WAITING 状态
        require = {
            cur_stage: fsm.WAITING,
        }

        # 如果有前置阶段，要求前置阶段必须是 SUCCESS
        if prev_stage:
            require[prev_stage] = {TaskStatus.SUCCESS}

        # 直接复用 query_stage_status，它内部已经处理了 session
        return self.query_stage_status(
            require=require,
            batch_id=batch_id,
            limit=limit,
        )
    
    def query_working_tasks(
        self,
        cur_stage: TaskStage,
        batch_id: int | None = None,
        limit: int | None = None,
    ) -> list[BatchTask]:
        """
        查询正在处理的任务
        """
        # 状态转换要求
        require = {
            cur_stage: fsm.WORKING,
        }
        return self.query_stage_status(
            require=require,
            batch_id=batch_id,
            limit=limit,
        )

    def query_done_tasks(
        self,
        cur_stage: TaskStage,
        batch_id: int | None = None,
        limit: int | None = None,
    ) -> list[BatchTask]:
        """
        查询已完成的任务
        """
        # 状态转换要求
        require = {
            cur_stage: fsm.DONE,
        }
        return self.query_stage_status(
            require=require,
            batch_id=batch_id,
            limit=limit,
        )

    def update_task_raw(
        self,
        task: BatchTask,
        status: TaskStatus | None = None,
        stage: TaskStage | None = None,
        *,
        results: dict | None = None,
        errors: dict | None = None,
        persist: bool = True,
        unsafe: bool = False,
        refresh: bool = True,
    ):
        """
        更新任务阶段状态到数据库
        如果 task 对象来自另一个 session，需先 add 到当前 session。
        """
        with self.db.session() as session:
            # 重新关联对象到当前线程的 session
            session.add(task)
            
            if stage is not None:
                task.stage = stage

            if status is not None:
                if unsafe:
                    fsm.unsafe_trans(task, status)
                else:
                    fsm.trans(task, status)

            if results is not None:
                # 重新赋值以确保触发 SQLModel 的 JSON 变更检测
                new_results = dict(task.results)
                new_results.update({task.stage: results})
                task.results = new_results
            
            if errors is not None:
                new_errors = dict(task.errors)
                new_errors.update({task.stage: errors})
                task.errors = new_errors

            if persist:
                session.commit()
                if refresh:
                    session.refresh(task)

    def debug_print(self, task: BatchTask, msg: str):
        """更新任务的 debug_msg 字段，类似 print，可用于运行时调试"""
        with self.db.session() as session:
            session.add(task)  # 重新关联到当前 session（跨 session 安全）
            task.debug_msg = msg
            task.updated_at = datetime.now()
            session.commit()

    def delete_batch(self, batch_id: int):
        text = input(f"确定要删除批次 {batch_id} 吗? (y/n)")
        if text.lower() != "y":
            logger.info("取消删除")
            return

        with self.db.session() as session:
            statement = select(BatchTask).where(BatchTask.batch_id == batch_id)
            tasks = session.exec(statement).all()
            for task in tasks:
                session.delete(task)
            session.commit()
        logger.info(f"成功删除批次 {batch_id}")



    def resume_batch(self, batch_id: int | None, resume_failed: bool = False, resume_canceled: bool = False):
        
        logger.info(f"正在恢复 {batch_id} 任务...")
        
        st = TaskStatus
        with self.db.session() as session:
            # 获取需要恢复的任务 - 直接在SQL层面筛选当前状态
            statement = select(BatchTask)
            if batch_id is not None:
                statement = statement.where(BatchTask.batch_id == batch_id)
            
            # 构建需要恢复的状态列表
            target_statuses = [st.PROCESSING]  # WORKING 状态只有 PROCESSING
            if resume_failed:
                target_statuses.append(st.FAILED)
            if resume_canceled:
                target_statuses.append(st.CANCELED)
            
            # 在数据库层面筛选状态，避免加载所有任务到内存
            statement = statement.where(col(BatchTask.status).in_(target_statuses))
            
            tasks_to_resume = session.exec(statement).all()
            
            count = 0
            for task in track(tasks_to_resume, "resumimg"):
                task.retries = 0  # 重置重试次数
                fsm.unsafe_trans(task, st.PENDING)
                count += 1
            
            session.commit()
            logger.success(f"成功恢复 {count} 个任务为 PENDING 状态")


    def export_stage_info(
        self,
        stage: TaskStage,
        batch_id: int | None = None,
        output_path: Path | str | None = None,
    ) -> list[dict]:

        tasks = self.query_done_tasks(stage, batch_id)

        # 提取结果
        exported = []
        for task in tasks:
            data = {
                "batch_id": task.batch_id,
                "task_id": task.task_id,
                "file_path": task.file_path,
                "task_params": task.task_params.get(stage.value, {}),
                "result": task.results.get(stage.value, {}),
                "errors": task.errors.get(stage.value, {}),
            }
            exported.append(data)

        # 可选：写入文件
        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(exported, f, ensure_ascii=False, indent=2)

            logger.info(f"已导出 {len(exported)} 条 {stage.value} 阶段结果到 {output_path}")

        return exported
    

    def export_all(
        self,
        require: dict[TaskStage, set[TaskStatus]] | None = None,
        batch_id: int | None = None,
    ) -> list[dict]:
        """
        导出所有结果
        """
        if require is None:
            tasks = self.query_tasks(batch_id=batch_id)
        else:
            tasks = self.query_stage_status(require, batch_id)
        
        exported = [task.model_dump() for task in tasks]

        logger.info(f"已导出 {len(exported)} 条结果")

        return exported


    def export_to_db(self, new_db_path: Path | str, tasks: list[BatchTask]):
        new_db = Database(new_db_path, backup=False)
        
        with new_db.session() as session:  # 创建全新对象，无 Session 绑定
            new_tasks = [BatchTask(**task.model_dump()) for task in tasks]
            session.add_all(new_tasks)
            session.commit()
        
        print(f"成功将 {len(tasks)} 条任务保存到 {new_db_path}")


    def export_batchs_to_db(self, output_dir: Path | str):
        """
        将指定批次的导出结果保存到数据库
        """
        output_dir = Path(output_dir)
        btask_ids = self.list_batche_id()

        for batch_id in btask_ids:
            new_db_path = output_dir / f"{batch_id}.db"
            tasks = self.query_tasks(batch_id)
            self.export_to_db(new_db_path, tasks)

        logger.info(f"成功将 {len(btask_ids)} 个批次保存到 {output_dir}")
        

if __name__ == "__main__":
    
    from codetiming import Timer
    
    db_path = "/data/clk/tasks.jim_200.db"
    # db_path = "data/db/desc/tasks.jim_200.db"
    tm = TaskManager(db_path, False)
    
    tm.db.engine.echo = True  # 开启SQL日志
    
    with Timer(text="查询总任务数量用时: {:0.2f} sec"):
        total = tm.count_tasks()
        print(total)