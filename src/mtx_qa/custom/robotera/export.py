from pathlib import Path

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage
import orjson

def export_json(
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
    # 导出原始结果
    results = tm.export_results(TaskStage.VLM, batch_id)

    # 可选：解析 clip_info 字段（如果它是字符串形式的 JSON）
    for item in results:
        if not item.get("result"):
            continue

        item["result"].pop("duration_sec", None)

        item["result"].pop("clip_info", None)
        # if isinstance(item["result"]["clip_info"], str):
        #     try:
        #         item["result"]["clip_info"] = orjson.loads(item["result"]["clip_info"])
        #     except Exception as e:
        #         rprint(f"Failed to parse clip_info: {e}")

    # 保存为 JSON
    if output_dir is not None:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        json_path = output_dir / f"{db_path.stem}.json"
        with open(json_path, "wb") as f:
            f.write(orjson.dumps(results, option=orjson.OPT_INDENT_2))

        print(f"Saved JSON to: {json_path}")

        jsonl_path = output_dir / f"{db_path.stem}.jsonl"
        with open(jsonl_path, "wb") as f:
            for item in results:
                f.write(orjson.dumps(item))
                f.write(b"\n")

        print(f"Saved JSONL to: {jsonl_path}")

    return results


if __name__ == "__main__":
    from rich import print as rprint  # 仍可保留用于结构化数据打印

    db_path = "data/db/tasks.138.db"
    output_dir = "data/exports"

    batch_id = -1  # 最新批次

    rets = export_json(db_path, output_dir)
    
    rprint(rets[:3])  # 仅打印前 3 条数据