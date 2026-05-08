
import time

from rich import print as rprint

from mtx_qa.db.manager import TaskManager

tm = TaskManager()

register_id = tm.get_last_batch_id()

if register_id is not None:
    tm.delete_batch(register_id)
