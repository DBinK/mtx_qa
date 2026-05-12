
import time

from rich import print as rprint

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import TaskStage, TaskStatus

tm = TaskManager(auto_backup=True)

batch_id = tm.get_last_batch_id()
rprint(batch_id)

meta_failed = tm.query_stage_status({TaskStage.META: {TaskStatus.PENDING}}, batch_id)
rprint(meta_failed[0]) 

input("输入任意键继续")

for task in meta_failed:
    tm.reset_a_task(task)

# breakpoint()

# task_id = 22
# # task_id = 30156
# task_id = 1911

# ret = tm.get_task_by_task_id(task_id)
# task = ret.unwrap()
# rprint(task)

# print(tm.is_runable_tasks(task, TaskStage.VLM))

# # tm.reset_a_task(task, TaskStage.VLM)
# tm.reset_a_task(task, TaskStage.META)

# ret = tm.get_task_by_task_id(task_id)
# task = ret.unwrap()
# rprint(task)