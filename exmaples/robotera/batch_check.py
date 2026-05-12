
import time

from rich import print as rprint

from mtx_qa.db.manager import TaskManager

tm = TaskManager("data/db/tasks.db", auto_backup=False)

# 列出所有批次
btask_ids = tm.list_batche_id()
rprint(btask_ids)

for batch_id in btask_ids:
    summary = tm.get_stage_summary(batch_id)
    rprint(summary)

# tasks = tm.query_tasks(btask_ids[0])
# tm.export_to_db(f"data/db/robotera/{btask_ids[0]}.db", tasks)

tm.export_batchs_to_db("./data/db/robotera")

# # 删除批次
# btask_ids = [
#     # 1778306791,
#     1778308550,
#     1778309280,
#     1778314135,
#     1778317342,
#     1778317374,
#     # 1778324937,
#     1778325119,
#     # 1778325160,
# ]
# print("即将删除, 请确认")
# rprint(btask_ids)
# breakpoint()

# tm = TaskManager(auto_backup=True)
# for batch_id in btask_ids:
#     tm.delete_batch(batch_id)


# batch_id = tm.get_last_batch_id()  # 最新批次
# if batch_id is not None:
#     tm.delete_batch(batch_id)
