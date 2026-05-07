from datetime import datetime

from mtx_qa.db.schema import BatchTask, TaskStatus

from rich import print as rprint

class TaskStateMachine:
    """任务状态机"""

    # 状态集合
    WAITING = {TaskStatus.PENDING, TaskStatus.RETRY}
    WORKING = {TaskStatus.PROCESSING}
    DONE = {TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.CANCELED}

    # 合法转移映射
    TRANS: dict[TaskStatus, set[TaskStatus]] = {
        TaskStatus.PENDING: {TaskStatus.PROCESSING, TaskStatus.CANCELED},
        TaskStatus.RETRY: {TaskStatus.PROCESSING, TaskStatus.CANCELED},
        TaskStatus.PROCESSING: {TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.CANCELED},
        TaskStatus.SUCCESS: {TaskStatus.PENDING, TaskStatus.PROCESSING},  # 继续处理下一阶段
    }

    @classmethod
    def is_waiting(cls, status: TaskStatus) -> bool:
        return status in cls.WAITING

    @classmethod
    def is_working(cls, status: TaskStatus) -> bool:
        return status in cls.WORKING

    @classmethod
    def is_done(cls, status: TaskStatus) -> bool:
        return status in cls.DONE

    @classmethod
    def can_trans(cls, cur: TaskStatus, nxt: TaskStatus) -> bool:
        return nxt in cls.TRANS.get(cur, set())

    @classmethod
    def trans(cls, task: BatchTask, new_status: TaskStatus) -> None:
        if not cls.can_trans(task.status, new_status):
            raise ValueError(f"非法状态: {task.status} -> {new_status}")

        now = datetime.now()
        task.status = new_status
        task.stage_status[task.stage.value] = task.status.value
        task.updated_at = now

        # 记录开始时间：进入工作状态且尚未记录开始时
        if new_status == TaskStatus.PROCESSING and task.started_at is None:
            task.started_at = now

        # 记录结束时间：进入终态
        if cls.is_done(new_status):
            task.ended_at = now

        # 增加重试次数：进入重试状态
        if new_status == TaskStatus.RETRY:
            task.retries += 1