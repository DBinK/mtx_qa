from pathlib import Path

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
from mtx_qa.db.schema import BatchTask
import polars as pl
import json


def export_task_to_dict(task: BatchTask) -> dict:
    return {
        "batch_id": task.batch_id,
        "task_id": task.task_id,
        "file_path": task.file_path,
        # "task_params": json.dumps(task.task_params, ensure_ascii=False),
        "META": task.stage_status[TaskStage.META],
        "VLM": task.stage_status[TaskStage.VLM],
        "META_ret": json.dumps(task.results.get(TaskStage.META, {}), ensure_ascii=False),
        "VLM_ret": json.dumps(task.results.get(TaskStage.VLM, {}), ensure_ascii=False),
        "errors": json.dumps(task.errors, ensure_ascii=False),
        "batch_note": task.batch_note,
    }

def export_tasks(
    db_path: Path | str, 
    batch_id: int | None = -1  # -1 时表最新批次
    ) -> list[dict]:
    """
    导出指定批次的 VLM 阶段结果为 JSON 和 JSONL 文件
    """
    db_path = Path(db_path)

    # 初始化数据库管理器
    tm = TaskManager(db_path, auto_backup=False)

    if batch_id == -1:  # 最新批次
        batch_id = tm.get_last_batch_id()

    print(f"Exporting batch: {batch_id}")

    tasks = tm.query_tasks(batch_id=batch_id)
    tasks_list = [export_task_to_dict(task) for task in tasks]
    
    return tasks_list
        
def tasks_to_csv(tasks_list: list[dict], output_dir: Path | str):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"b{tasks_list[0]['batch_id']}.csv"
    
    df = pl.DataFrame(tasks_list)
    df.write_csv(output_path)


if __name__ == "__main__":
    from rich import print as rprint  # 仍可保留用于结构化数据打印

    db_path = "data/db/tasks.db"
    output_dir = "data/exports/"

    batch_id = -1  # 最新批次

    rets = export_tasks(db_path, -1)
    
    rprint(rets[:3])  # 仅打印前 3 条数据

    tasks_to_csv(rets, output_dir)