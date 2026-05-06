from mtx_qa.db.schema import BatchTask, TaskStatus, TaskStage
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import get_config
from mtx_qa.vlm.prompt import build_messages


class Runner:
    def run(self, task: BatchTask):
        raise NotImplementedError


class MetaFilter(Runner):
    def run(self, task: BatchTask):
        # 读取参数
        params = task.task_params.get(TaskStage.META, {})

        # 做事
        return {"score": 0.9, "issue": "这个任务有问题"}
        

class SampleFrame(Runner):
    def run(self, task: BatchTask):
        # 读取参数
        params = task.task_params.get(TaskStage.SAMPLE, {})


class VLMCheck(Runner):
    def run(self, task: BatchTask):
        # 读取参数
        vlm_params  = task.task_params.get(TaskStage.VLM, {})
        clip_info: dict = vlm_params.get("clip_info", {})

        return {
            "VLM": {
                "task": "stack",
                "desc": "Stack the block onto another block on a blue tablecloth with a pink background while sitting.",
            }
        }

class Worker():
    def __init__(self):
        self.runners = {
            "FILTER": MetaFilter(),
            "POST_PROCESS": SampleFrame(),
            "VLM": VLMCheck(),
        }
    

