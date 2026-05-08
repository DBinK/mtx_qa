import time
from pathlib import Path

from mtx_qa.utils.log import logger
from sqlmodel import Session, cast, col, desc, select

from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.db.engine import create_session
from mtx_qa.db.fsm import TaskStateMachine as fsm

from rich import print as rprint

class TaskManager:
    def __init__(self, session: Session = create_session()) -> None:
        self.session = session

    def register_batch(
        self,
        file_paths: list[Path],
        task_params: dict[TaskStage, dict],
        batch_note: str | None = None,
        pipe_ver: str | None = None,
    ) -> int:
        """
        注册一个新批次，所有任务共享相同的 task_params
        使用当前时间的 Unix 时间戳作为 batch_id
        """
        batch_id = int(time.time())
        tasks = []
        
        for path in file_paths:
            task = BatchTask(
                batch_id=batch_id,
                batch_note=batch_note,
                file_path=path.as_posix(),
                task_params=task_params, # type: ignore
            )
            if pipe_ver is not None:
                task.pipe_ver = pipe_ver
            tasks.append(task)

        self.session.add_all(tasks)
        self.session.commit()
        logger.info(f"成功注册批次 {batch_id}, 共包含 {len(tasks)} 个任务")
        
        return batch_id

    def register_tasks(
        self,
        task_params_list: list[dict],
        batch_note: str | None = None,
        pipe_ver: str | None = None,
    ) -> int:
        """
        注册一个新批次，每个任务可拥有独立的 task_params 配置
        此时 file_path 应包含在 task_params 中, 所以不需要单独传入
        
        Args:
            file_task_pairs: 列表，每个元素为 (文件路径, 该任务的阶段参数字典)
            batch_note: 批次备注
            pipe_ver: 流水线版本号
        
        Returns:
            batch_id: 批次 ID（Unix 时间戳）
        """
        if not task_params_list:
            raise ValueError("file_task_pairs 不能为空")

        batch_id = int(time.time())
        tasks = []

        for params in task_params_list:
            task = BatchTask(
                batch_id=batch_id,
                batch_note=batch_note,
                file_path=params.get("file_path", ""),
                task_params=params, 
            )
            if pipe_ver is not None:
                task.pipe_ver = pipe_ver
            tasks.append(task)

        self.session.add_all(tasks)
        self.session.commit()
        logger.info(f"成功注册批次 {batch_id}, 共包含 {len(tasks)} 个独立参数任务")
        
        return batch_id

    def get_last_batch_id(self) -> int | None:
        """
        获取最后一个批次 ID
        """
        statement = select(BatchTask.batch_id).order_by(desc(BatchTask.batch_id)).limit(1)
        return self.session.exec(statement).first()

    def _base_query(self, batch_id: int | None = None):
        statement = select(BatchTask)
        if batch_id is not None:
            statement = statement.where(BatchTask.batch_id == batch_id)

        return statement


    def query_tasks(
        self,
        batch_id: int | None = None,
        stage: set[TaskStage] | None = None,
        status: set[TaskStatus] | None = None,
    ) -> list[BatchTask]:
        """
        查询当前任务阶段和状态
        """
        statement = self._base_query(batch_id)

        if stage:
            statement = statement.where(
                col(BatchTask.stage).in_(stage)
            )

        if status:
            statement = statement.where(
                col(BatchTask.status).in_(status)
            )

        return list(self.session.exec(statement).all())


    def query_stage_status(
        self,
        require: dict[TaskStage, set[TaskStatus]],
        batch_id: int | None = None,
    ) -> list[BatchTask]:
        """
        查询运行记录中的阶段和状态
        """
        statement = self._base_query(batch_id)

        for stage, statuses in require.items():
            statement = statement.where(
                col(BatchTask.stage_status)
                .op("->>")(stage.value)
                .in_([s.value for s in statuses])
            )
        return list(self.session.exec(statement).all())


    def query_runnable_tasks(
        self,
        cur_stage: TaskStage,
        prev_stage: TaskStage | None = None,
        batch_id: int | None = None,
    ) -> list[BatchTask]:
        """
        查询可运行的任务
        """
        require = {
            cur_stage: fsm.WAITING,
        }

        if prev_stage:
            require[prev_stage] = {
                TaskStatus.SUCCESS
            }

        return self.query_stage_status(
            require=require,
            batch_id=batch_id,
        )

    def persist_task(self, task: BatchTask):
        """更新任务到数据库"""
        self.session.add(task)
        self.session.commit()
        self.session.refresh(task)

    def trans_status(self, task: BatchTask, status: TaskStatus, persist: bool = True):
        fsm.trans(task, status)
        if persist:  # 持久化
            self.persist_task(task)

    def update_task(
        self,
        task: BatchTask,
        status: TaskStatus | None = None,
        stage: TaskStage | None = None,   # 阶段
        *,
        results: dict | None = None,  
        errors: dict | None = None,   
        persist: bool = True,  # 是否持久化到数据库
        unsafe: bool = False,
    ):
        """更新任务阶段状态到数据库"""

        task.stage = stage if stage is not None else task.stage

        if status is not None:
            if unsafe:
                fsm.unsafe_trans(task, status)
            else:
                fsm.trans(task, status)

        if results is not None:
            task.results.update({task.stage: results})
        
        if errors is not None:
            task.errors.update({task.stage: errors})

        if persist:  # 持久化
            self.persist_task(task)

    def delete_batch(self, batch_id: int):
        """删除批次"""
        text = input(f"确定要删除批次 {batch_id} 吗? (y/n)")
        if text != "y":
            logger.info("取消删除")
            return
        tasks = self.query_tasks(batch_id=batch_id)
        for task in tasks:
            self.session.delete(task)
        self.session.commit()
        logger.info(f"成功删除批次 {batch_id}")
    

    def resume_batch(self, batch_id: int | None, resume_failed: bool = False, resume_canceled: bool = False):
        """恢复中断的批次"""
        st = TaskStatus
        # 把正在处理的任务恢复等待处理
        working_tasks = self.query_tasks(batch_id, status=fsm.WORKING)
        for task in working_tasks:
            fsm.unsafe_trans(task, st.PENDING)
        logger.info(f"恢复了 {len(working_tasks)} 个正在处理的任务为 PENDING 状态")
        self.session.commit()

        # 把失败任务恢复为等待处理
        if resume_failed:
            failed_tasks = self.query_tasks(batch_id, status={st.FAILED})
            for task in failed_tasks:
                fsm.unsafe_trans(task, st.PENDING)
            logger.info(f"恢复了 {len(failed_tasks)} 个 FAILED 的任务为 PENDING 状态")
            self.session.commit()
        
        # 把取消的任务恢复为等待处理
        if resume_canceled:
            canceled_tasks = self.query_tasks(batch_id, status={st.CANCELED})
            for task in canceled_tasks:
                fsm.unsafe_trans(task, st.PENDING)
            logger.info(f"恢复了 {len(canceled_tasks)} 个 CANCELED 的任务为 PENDING 状态")
            self.session.commit()
