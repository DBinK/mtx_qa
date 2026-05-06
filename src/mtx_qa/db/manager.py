import time
from datetime import datetime
from pathlib import Path

from loguru import logger
from rich import print as rprint
from sqlmodel import Session, desc, select

from vlm_xd.db.schema import BatchTask, TaskStage, TaskStatus
from vlm_xd.db.state_machine import TaskStateMachine


class TaskManager:
    def __init__(self, session: Session) -> None:
        self.session = session

    def register_batch(
        self,
        file_paths: list[str | Path],
        task_params: dict[str, object],
        batch_name: str | None = None
    ) -> int:
        """
        注册一个新批次
        使用当前时间的 Unix 时间戳作为 batch_id
        """
        batch_id = int(time.time())
        tasks = []
        
        for path in file_paths:
            # 第一时间转换为 Path 对象, 并存入模型
            p = Path(path)
            task = BatchTask(
                batch_id=batch_id,
                batch_name=batch_name,
                file_path=str(p),
                task_params=task_params
            )
            tasks.append(task)

        self.session.add_all(tasks)
        self.session.commit()
        logger.info(f"成功注册批次 {batch_id}, 共包含 {len(tasks)} 个任务")
        
        return batch_id

    def get_last_batch_id(self) -> int | None:
        """
        获取最后一个批次 ID
        """
        statement = select(BatchTask.batch_id).order_by(desc(BatchTask.batch_id)).limit(1)
        return self.session.exec(statement).first()

    def query_tasks(
        self,
        batch_id: int | None = None,
        stage: TaskStage | None = None,
        status: TaskStatus | None = None
    ) -> list[BatchTask]:
        """
        灵活查询任务列表
        """
        statement = select(BatchTask)
        
        if batch_id is not None:
            statement = statement.where(BatchTask.batch_id == batch_id)
        if stage is not None:
            statement = statement.where(BatchTask.stage == stage)
        if status is not None:
            statement = statement.where(BatchTask.status == status)
            
        return list(self.session.exec(statement).all())

    def update_task(
        self,
        task: BatchTask,
        new_stage: TaskStage | None = None,
        new_status: TaskStatus | None = None,
        result_data: dict[str, object] | None = None,
        error_msg: str | None = None
    ) -> None:
        """
        统一的状态更新总线
        处理状态流转、时间字段更新、以及各种 JSON 字段的同步
        """
        now = datetime.now()
        task.updated_at = now

        # 处理时间审计
        if task.started_at is None and new_status == TaskStatus.PROCESSING:
            task.started_at = now
            
        if new_status in {TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.CANCELED}:
            task.ended_at = now

        # 更新核心阶段与状态
        if new_stage is not None:
            task.stage = new_stage
        if new_status is not None:
            task.status = new_status

        # 触发 SQLAlchemy 的 JSON 字段更新 (需要重新赋值)
        current_stage_status = dict(task.stage_status)
        current_stage_status[task.stage.value] = task.status.value
        task.stage_status = current_stage_status

        # 记录成功结果
        if result_data is not None:
            current_results = dict(task.results)
            current_results[task.stage.value] = result_data
            task.results = current_results

        # 记录报错信息
        if error_msg is not None:
            current_errors = dict(task.errors)
            current_errors[task.stage.value] = error_msg
            task.errors = current_errors

        self.session.add(task)
        self.session.commit()
        self.session.refresh(task)
        
        logger.debug(f"任务 [bold cyan]{task.task_id}[/] 状态已更新为 {task.stage.value} -> {task.status.value}")


    def handle_task_failure(self, task: BatchTask, error_msg: str) -> None:
        """
        专门处理失败与重试逻辑
        """
        task.retries += 1
        if task.retries >= task.max_retries:
            logger.error(f"任务 {task.task_id} 已达最大重试次数, 标记为 FAILED")
            self.update_task(task, new_status=TaskStatus.FAILED, error_msg=error_msg)
        else:
            logger.warning(f"任务 {task.task_id} 遇到错误, 准备重试 ({task.retries}/{task.max_retries})")
            # 这里可以扩展计算 next_retry_at 进行指数退避
            self.update_task(task, new_status=TaskStatus.RETRY, error_msg=error_msg)