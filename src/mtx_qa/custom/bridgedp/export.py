from pathlib import Path

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
import orjson

def export_csv(
        db_path: Path | str, 
        output_dir: Path | str | None,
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

    if batch_id is not None:
        ret = tm.get_a_task_by_batch_id(batch_id)
        if ret.is_ok():
            task = ret.unwrap()
            rprint(task)

if __name__ == "__main__":
    from rich import print as rprint  # 仍可保留用于结构化数据打印

    db_path = "data/db/tasks.db"
    output_dir = "data/exports"

    batch_id = -1  # 最新批次

    rets = export_csv(db_path, output_dir)
    
    rprint(rets[:3])  # 仅打印前 3 条数据