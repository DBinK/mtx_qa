
from datetime import datetime
from mtx_qa.utils.log import logger

from rich import print as rprint
from pathlib import Path

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus


# 全局任务管理器实例

class StageWorker:
    def __init__(self, manager: TaskManager, stage: TaskStage):
        self.manager = manager
        self.stage = stage

    def run(self, task: BatchTask):
        
        with logger.contextualize(task_id=task.task_id):

            try:
                # 更新任务状态为 PROCESSING (相当于加锁, 不让再次被注册进来)
                self.manager.update_task(
                    task,
                    TaskStatus.PROCESSING,
                    self.stage, 
                )

                # 调用子类实现的 process 方法
                self.process(task)

            # 如果有任何异常, 则更新任务状态
            except Exception as e:
                self.manager.update_task(
                    task,
                    status=TaskStatus.FAILED,
                    errors={"msg": str(e)},
                )
                logger.error(f"{task.task_id} {Path(task.file_path).name} {self.stage} failed: {e}")

            # finally:  # 确保保存数据到数据库
            #     task.ended_at = datetime.now()
            #     self.manager.update_task(task)

    def process(self, task: BatchTask):
        """等待子类实现"""
        raise NotImplementedError


# ==============================================================================

# 2个自定义 Workers 的例子: 

# from mtx_qa.media.metadata import FilterRules, video_filter
# from mtx_qa.media.sample import extract_frames
# from mtx_qa.vlm.b64 import cv2_list_to_base64
# from mtx_qa.vlm.chatbot import ChatBot
# from mtx_qa.vlm.config import get_config
# from mtx_qa.vlm.prompt import build_messages
# from mtx_qa.vlm.structs import FrameCheckResult
# from mtx_qa.utils.log import logger

# class MetaFilter(StageWorker):
#     stage = TaskStage.META   # 赋值当前 Worker 对应的阶段
#     def process(self, task: BatchTask):
#         assert task.file_path is not None, "file_path is None"  # 已经在外部检查

#         # 读取参数
#         params = task.task_params[TaskStage.META]
#         meta_rules = FilterRules.model_validate(params)
        
#         # 执行元数据检测
#         ret_filter = video_filter(task.file_path, meta_rules)
        
#         # 更新任务状态
#         if ret_filter.passed:
#             self.manager.update_task(
#                 task,
#                 status=TaskStatus.SUCCESS,
#                 results=ret_filter.model_dump(),
#             )
#         else:
#             self.manager.update_task(
#                 task,
#                 status=TaskStatus.FAILED,
#                 results=ret_filter.model_dump(),
#                 errors={"msg": ret_filter.reasons},
#             )


# class VLMCheck(StageWorker):
#     stage = TaskStage.VLM
#     def process(self, task: BatchTask):
#         assert task.file_path is not None, "file_path is None"  # 已经在外部检查
#         vid_path = Path(task.file_path)
        
#         # 读取参数
#         params  = task.task_params[TaskStage.VLM]
        
#         model_id = params["model_id"]
#         config = get_config(model_id)
#         chatbot = ChatBot(config, silent=True)

#         max_width = params.get("max_width", 720)
#         num_frames = params.get("num_frames", None) 
#         interval_sec = params.get("interval_sec", None)
#         # 注: num_frames / interval_sec 这两个参数只能二选一
#         assert num_frames or interval_sec, "num_frames or interval_sec must be set"

#         # 抽帧
#         # logger.info(f"抽帧 {task.file_path}")
#         img_cv2_list = extract_frames(
#             vid_path,
#             max_width=max_width,
#             interval_sec=interval_sec,
#             num_frames=num_frames,
#         )

#         # 构建 VLM 消息
#         img_b64_list = cv2_list_to_base64(img_cv2_list)
#         msgs = build_messages(img_b64_list)

#         # logger.info(f"VLM 检查 {vid_path.name}")
#         ret_str = chatbot.chat_with_messages(msgs)
        
#         if ret_str.is_err():
#             logger.error(f"VLM 检查失败: {vid_path.name} {ret_str.unwrap_err()}")
#             self.manager.update_task(
#                 task, status=TaskStatus.FAILED, errors={"msg": ret_str.unwrap_err()}
#             )
#             return

#         ret_json = chatbot.extract_json(ret_str.unwrap())
        
#         if ret_json.is_err():
#             logger.error(f"VLM 检查失败: {vid_path.name} {ret_json.unwrap_err()}")
#             self.manager.update_task(
#                 task, status=TaskStatus.FAILED, errors={"msg": ret_json.unwrap_err()}
#             )
#             return

#         check_result = FrameCheckResult.from_json(ret_json.unwrap())
#         results_dict = check_result.model_dump()
#         self.manager.update_task(
#             task,
#             status=TaskStatus.SUCCESS,
#             results=results_dict,
#         )
#         logger.success(f"VLM 检查成功: {vid_path.name} {check_result.comment}")


