
from datetime import datetime

from mtx_qa.db.schema import BatchTask, TaskStatus, TaskStage
from mtx_qa.media.metadata import FilterRules, video_filter
from mtx_qa.media.sample import extract_frames
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import get_config, ModelID
from mtx_qa.vlm.prompt import build_messages
from mtx_qa.vlm.structs import FrameCheckResult

from mtx_qa.db.manager import TaskManager

# 全局任务管理器实例
MANAGER = TaskManager()

class StageRunner:
    manager = MANAGER
    session = MANAGER.session
    def run(self, task: BatchTask):
        raise NotImplementedError


class MetaFilter(StageRunner):
    def run(self, task: BatchTask):
        assert task.file_path is not None, "file_path is None"  # 已经在外部检查

        # 读取参数
        params = task.task_params[TaskStage.META]
        meta_rules = FilterRules.model_validate(params)
        
        # 执行元数据检测
        ret_filter = video_filter(task.file_path, meta_rules)
        
        # 更新任务状态
        if ret_filter.passed:
            self.manager.update_task(
                task,
                status=TaskStatus.SUCCESS,
                results=ret_filter.model_dump(),
            )
        else:
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                results=ret_filter.model_dump(),
                errors={"msg": ret_filter.reasons},
            )


# vlm_config = {
#     "model_id": ModelID.ALIYUN,
#     "max_width": 720,
#     "num_frames": 5,
#     # "interval_sec": 1.0,
# }

class VLMCheck(StageRunner):
    def run(self, task: BatchTask):
        assert task.file_path is not None, "file_path is None"  # 已经在外部检查
        
        # 读取参数
        params  = task.task_params[TaskStage.VLM]
        
        model_id = params["model_id"]
        config = get_config(model_id)
        chatbot = ChatBot(config, silent=True)

        max_width = params.get("max_width", 720)
        num_frames = params.get("num_frames", None)  # 注: 这两个参数只能二选一
        interval_sec = params.get("interval_sec", None)
        
        # 抽帧
        img_cv2_list = extract_frames(
            task.file_path,
            max_width=max_width,
            interval_sec=interval_sec,
            num_frames=num_frames,
        )

        # 构建 VLM 消息
        img_b64_list = cv2_list_to_base64(img_cv2_list)
        msgs = build_messages(img_b64_list)
   
        ret_str = chatbot.chat_with_messages(msgs)
        if ret_str.is_err():
            self.manager.update_task(
                task, status=TaskStatus.FAILED, errors={"msg": ret_str.unwrap_err()}
            )
            return

        ret_json = chatbot.extract_json(ret_str.unwrap())
        
        if ret_json.is_err():
            self.manager.update_task(
                task, status=TaskStatus.FAILED, errors={"msg": ret_json.unwrap_err()}
            )
            return

        check_result = FrameCheckResult.from_json(ret_json.unwrap())
        self.manager.update_task(
            task,
            status=TaskStatus.SUCCESS,
            results=check_result.model_dump(),
        )
    

class Worker():
    def __init__(self, manager: TaskManager = MANAGER):
        self.manager = manager
        self.runners: dict[TaskStage, StageRunner] = {
            TaskStage.META: MetaFilter(),
            TaskStage.VLM: VLMCheck(),
        }
    
    def run(self, task: BatchTask):
        # 更新任务开始时间
        task.started_at = datetime.now()
        self.manager.persist_task(task)
        
        for stage, runner in self.runners.items():
            try: 
                if task.file_path is None:  # 检查是否为 None
                    self.manager.update_task(
                        task,
                        TaskStatus.FAILED,
                        errors={"msg": "file_path is None"},
                    )
                    break

                # 检查是否是重试的任务
                if task.status == TaskStatus.RETRY:
                    task.retries += 1
                    self.manager.persist_task(task)
                
                # 标记为处理中
                self.manager.update_task(
                    task,
                    stage=stage,  # 此处需要更新 stage
                    status=TaskStatus.PROCESSING,
                )

                # 开始运行步骤
                runner.run(task)

                # 如果还能重试, 就标记为重试等待中
                if task.status == TaskStatus.FAILED and task.retries < task.max_retries:
                    self.manager.update_task(
                        task,
                        status=TaskStatus.RETRY,
                    )

                self.manager.update_task(task)

            except Exception as e:
                self.manager.update_task(
                    task, status=TaskStatus.FAILED, errors={"msg": str(e)}
                )

        # 更新任务结束时间
        task.ended_at = datetime.now()
        self.manager.persist_task(task)