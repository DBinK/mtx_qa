from vlm_xd.db.schema import BatchTask
from vlm_xd.media.sample import extract_frames
from vlm_xd.vlm.b64 import cv2_list_to_base64
from vlm_xd.vlm.chatbot import ChatBot
from vlm_xd.vlm.config import get_config
from vlm_xd.vlm.prompt import build_messages
from vlm_xd.batch.prepare_tasks import ClipInfo

class Runner:
    def run(self, task: BatchTask):
        raise NotImplementedError
    

class VLMRunner(Runner):
    def run(self, task: BatchTask):
        # 读取参数
        vlm_params  = task.task_params.get("VLM", {})
        clip_info: dict = vlm_params.get("clip_info", {})

        return {
            "VLM": {
                "task": "stack",
                "desc": "Stack the block onto another block on a blue tablecloth with a pink background while sitting.",
            }
        }
    



class FilterRunner(Runner):
    def run(self, task: BatchTask):
        # 读取参数
        params = task.task_params.get("FILTER", {})

        # 做事
        return {"score": 0.9, "issue": "这个任务有问题"}
    
class PostRunner(Runner):
    def run(self, task: BatchTask):
        # 读取参数
        params = task.task_params.get("POST_PROCESS", {})
