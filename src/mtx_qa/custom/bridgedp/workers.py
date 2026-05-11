from datetime import datetime
from pathlib import Path

from rich import print as rprint

from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.db.worker import StageWorker
from mtx_qa.media.metadata import FilterRules, video_filter
from mtx_qa.media.sample import extract_frames
from mtx_qa.utils.log import logger
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import get_config
from mtx_qa.custom.bridgedp.prompt import build_messages
from mtx_qa.custom.bridgedp.structs import FrameCheckResult


class MetaFilter(StageWorker):
    
    def process(self, task: BatchTask):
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
                stage=TaskStage.META,
                results=ret_filter.model_dump(),
                # refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            logger.success(f"{task.file_path} meta passed")
        else:
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                stage=TaskStage.META,
                results=ret_filter.model_dump(),
                errors={"msg": ret_filter.reasons},
                # refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            logger.error(f"{task.file_path} meta failed")


class VLMCheck(StageWorker):

    def process(self, task: BatchTask):
        assert task.file_path is not None, "file_path is None"  # 已经在外部检查
        vid_path = Path(task.file_path)
        
        # 读取参数
        params  = task.task_params[TaskStage.VLM]
        
        model_id = params["model_id"]
        config = get_config(model_id)
        chatbot = ChatBot(config, silent=True)

        max_width = params.get("max_width", 720)
        num_frames = params.get("num_frames", None) 
        interval_sec = params.get("interval_sec", None)

        # 注: num_frames / interval_sec 这两个参数只能二选一
        assert num_frames or interval_sec, "num_frames interval_sec 必须指定一个参数"
        assert not (num_frames and interval_sec), "num_frames interval_sec 不能同时指定"   

        # 抽帧
        # logger.info(f"抽帧 {task.file_path}")
        img_cv2_list = extract_frames(
            vid_path,
            max_width=max_width,
            interval_sec=interval_sec,
            num_frames=num_frames,
        )

        # 构建 VLM 消息
        img_b64_list = cv2_list_to_base64(img_cv2_list)
        msgs = build_messages(img_b64_list)

        # logger.info(f"VLM 检查 {vid_path.name}")
        ret_str = chatbot.chat_with_messages(msgs)
        
        if ret_str.is_err():
            logger.error(f"VLM 检查失败: {vid_path.name} {ret_str.unwrap_err()}")
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                stage=TaskStage.VLM,
                errors={"msg": ret_str.unwrap_err()},
                refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            return

        ret_json = chatbot.extract_json(ret_str.unwrap())
        
        if ret_json.is_err():
            logger.error(f"VLM 检查失败: {vid_path.name} {ret_json.unwrap_err()}")
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                stage=TaskStage.VLM,
                errors={"msg": ret_json.unwrap_err()},
                refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            return

        check_result = FrameCheckResult.from_json(ret_json.unwrap())
        results_dict = check_result.model_dump()
        self.manager.update_task(
            task,
            status=TaskStatus.SUCCESS,
            stage=TaskStage.VLM,
            results=results_dict,
        )
        logger.success(f"VLM 检查成功: {vid_path.name} {check_result.comment}")


