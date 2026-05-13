import time
from dataclasses import dataclass
from typing import Sequence

from rich.progress import (
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    BarColumn,
    MofNCompleteColumn,
    TimeRemainingColumn,
)

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage


@dataclass
class ProgressCfg:
    """ 进度条配置, 若 BatchID 为 -1 时，则获取最新批次ID """
    db_path: str
    batch_id: int | None
    stages: Sequence[TaskStage]
    interval: float = 1.0 
    title: str = "任务进度监控"


class ProgressView:
    def __init__(self, config: ProgressCfg):
        """ 创建进度条 """
        self.config = config
        self.tm = TaskManager(config.db_path, False)
        
        if config.batch_id == -1:  # 如果批次ID为-1，则获取最新批次ID
            config.batch_id = self.tm.get_last_batch_id()

    def run(self) -> None:
        total_tasks = len(self.tm.query_tasks(self.config.batch_id))

        stage_task_map: dict[TaskStage, TaskID] = {}

        start = time.time()

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=None),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            MofNCompleteColumn(),
            TimeRemainingColumn(compact=False, elapsed_when_finished=True),
        ) as progress:

            # 创建每个阶段的进度条
            for stage in self.config.stages:
                stage_total = len(self.tm.query_tasks(self.config.batch_id, stage=[stage]))
                progress_task_id = progress.add_task(stage.value, total=stage_total)
                stage_task_map[stage] = progress_task_id

            while True:
                all_done = 0

                for stage in self.config.stages:
                    done = len(self.tm.query_done_tasks(stage, self.config.batch_id))
                    progress.update(stage_task_map[stage], completed=done)
                    all_done += done

                if all_done >= total_tasks:
                    progress.console.print("全部任务完成")
                    progress.console.print(f"耗时: {time.time() - start:.2f}s")
                    summary = self.tm.get_stage_summary(self.config.batch_id, self.config.stages)
                    progress.console.print(summary)
                    break

                time.sleep(self.config.interval)


if __name__ == "__main__":
    cfg = ProgressCfg(
        db_path="./data/db/tasks.db",
        batch_id=-1,
        stages=[TaskStage.META, TaskStage.VLM],
    )
    view = ProgressView(cfg)
    view.run()