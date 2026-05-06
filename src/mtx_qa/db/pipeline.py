from datetime import datetime

from mtx_qa.db.manager import TaskManager

from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.db.workers import MetaFilter, StageWorker, VLMCheck

# 定义全局 
WORKERS: dict[TaskStage, StageWorker] = {
    TaskStage.META: MetaFilter(),
    TaskStage.VLM: VLMCheck(),
}

MANAGER = TaskManager()


class Pipeline():
    def __init__(
        self,
        manager: TaskManager = MANAGER,
        workers: dict[TaskStage, StageWorker] = WORKERS,
    ):
        self.manager = manager
        self.workers = workers
    
    def run(self, task: BatchTask):
        # 更新任务开始时间
        task.started_at = datetime.now()
        self.manager.persist_task(task)

        for stage, runner in self.workers.items():
            try:
                if task.file_path is None:  # 检查是否为 None
                    self.manager.update_task(
                        task=task,
                        status=TaskStatus.FAILED,
                        errors={"msg": "file_path is None"},
                    )
                    break

                # 标记为处理中
                self.manager.change_status(task, TaskStatus.PROCESSING)

                # 开始运行步骤
                runner.run(task)

                # 如果还能重试, 就标记为重试等待中
                if task.status == TaskStatus.FAILED and task.retries < task.max_retries:
                    self.manager.change_status(task, TaskStatus.RETRY)

                self.manager.update_task(task)

            except Exception as e:
                self.manager.update_task(
                    task, status=TaskStatus.FAILED, errors={"msg": str(e)}
                )

        # 更新任务结束时间
        task.ended_at = datetime.now()
        self.manager.persist_task(task)