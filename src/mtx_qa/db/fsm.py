
from datetime import datetime

from mtx_qa.db.schema import BatchTask, TaskStatus


class TaskStateMachine:
    stat = TaskStatus
    waiting_statuses = {stat.PENDING, stat.RETRY}

    valid_transitions = {
        stat.PENDING: {stat.PROCESSING, stat.CANCELED},
        stat.RETRY: {stat.PROCESSING, stat.CANCELED},
        stat.PROCESSING: {stat.SUCCESS, stat.FAILED, stat.CANCELED},
    }

    @classmethod
    def can_change_status(cls, current_status: TaskStatus, new_status: TaskStatus) -> bool:
        return new_status in cls.valid_transitions.get(current_status, set())
    
    @classmethod
    def change_status(cls, task: BatchTask, new_status: TaskStatus):
        if new_status not in cls.valid_transitions.get(task.status, set()):
            raise ValueError(f"非法状态: {task.status} -> {new_status}")

        task.status = new_status  # 更新状态
        task.updated_at = datetime.now()

        if new_status == TaskStatus.PROCESSING and task.started_at is None:
            task.started_at = datetime.now()

        if new_status in (TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.CANCELED):
            task.ended_at = datetime.now()

        if new_status == TaskStatus.RETRY:
            task.retries += 1