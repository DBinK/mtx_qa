
from datetime import datetime

from vlm_xd.db.schema import BatchTask, TaskStatus


class TaskStateMachine:
    stat = TaskStatus
    valid_transitions = {
        stat.PENDING: {stat.PROCESSING, stat.CANCELED},
        stat.RETRY: {stat.PROCESSING, stat.CANCELED},
        stat.PROCESSING: {stat.SUCCESS, stat.FAILED, stat.CANCELED},
    }

    @classmethod
    def can_move(cls, current_status: TaskStatus, new_status: TaskStatus) -> bool:
        return new_status in cls.valid_transitions.get(current_status, set())
    
    @classmethod
    def transition(cls, task: BatchTask, new: TaskStatus):
        if new not in cls.valid_transitions.get(task.status, set()):
            raise ValueError(f"非法状态: {task.status} -> {new}")

        task.status = new
        task.updated_at = datetime.now()

        if new == TaskStatus.PROCESSING and task.started_at is None:
            task.started_at = datetime.now()

        if new in (TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.CANCELED):
            task.ended_at = datetime.now()

        if new == TaskStatus.RETRY:
            task.retries += 1