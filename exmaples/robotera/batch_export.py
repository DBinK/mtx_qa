
import time

from rich import print as rprint

from mtx_qa.db.manager import TaskManager
from mtx_qa.custom.robotera.export import export_json

db_path="data/db/tasks.db"
# db_path="data/db/robotera/0417-0426.db"
tm = TaskManager(db_path, False)

# 列出所有批次
btask_ids = tm.list_batche_id()
rprint(btask_ids)

for batch_id in btask_ids:
    summary = tm.get_stage_summary(batch_id)
    rprint(summary)

    export_json(db_path, "data/exports/robotera", batch_id)

# tasks = tm.query_tasks(btask_ids[0])
# tm.export_to_db(f"data/db/robotera/{btask_ids[0]}.db", tasks)

# tm.export_batchs_to_db("./data/db/robotera")

