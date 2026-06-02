from datetime import datetime
import os
from pathlib import Path
import time

from dotenv import load_dotenv
from rich import print as rprint

from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.db.worker import StageWorker
from mtx_qa.media.metadata import FilterRules, video_filter
from mtx_qa.media.sample import extract_frames
# from mtx_qa.utils.log import logger
from mtx_qa.utils.rlog import logger
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import get_config
from mtx_qa.custom.bridgedp.prompt_qc import build_messages
from mtx_qa.custom.bridgedp.structs import FrameCheckResult

from mtx_qa.custom.bridgedp.client import SynaDataClient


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
            logger.debug(f"{task.file_path} meta passed")
        else:
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                stage=TaskStage.META,
                results=ret_filter.model_dump(),
                errors={"msg": ret_filter.reasons},
                # refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            logger.error(f"{task.file_path} meta {ret_filter.reasons}")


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
        comment = check_result.comment[:10] if check_result.comment else None
        logger.info(f"VLM结果: {vid_path.name} {comment}")



class SynaData(StageWorker):
    def process(self, task: BatchTask):
        # 读取文件路径
        assert task.file_path is not None, "file_path is None"  # 已经在外部检查
        vid_path = Path(task.file_path)
        
        # 读取参数
        task_param  = task.task_params[TaskStage.MTX]
        timeout_sec = task_param.get("timeout_sec", 60*3)
        save_path = Path(task_param["save_path"])
        syna_worker_name = task_param["worker"]
        syna_paerams = task_param["params"]
        
        # 配置信息
        load_dotenv(override=True)
        BASE_URL = os.getenv("BASE_URL")
        USER = os.getenv("SYNADATA_USERNAME")
        PWD = os.getenv("SYNADATA_PASSWORD")
        assert BASE_URL is not None, "请在 .env 中设置 BASE_URL"
        assert USER is not None, "请在 .env 中设置 SYNADATA_USERNAME"
        assert PWD is not None, "请在 .env 中设置 SYNADATA_PASSWORD"

        client = SynaDataClient(BASE_URL, USER, PWD)
        
        try:
            syna_task_id = client.run_worker(syna_worker_name, vid_path, syna_paerams)
            self.manager.debug_print(task, f"{syna_task_id[:5]}: 提交任务成功")
            
            status = {}
            start_time = time.time()
            while True:
                time.sleep(1)  # 轮询间隔秒数
                status_data = client.get_task_status(syna_task_id)
                status = status_data.get('status')
                
                elapsed_time = time.time() - start_time
                
                if elapsed_time > timeout_sec:
                    self.manager.debug_print(task, f"{syna_task_id[:5]}: 超时")
                    self.manager.update_task(
                        task,
                        status=TaskStatus.FAILED,
                        stage=TaskStage.MTX,
                        errors={"msg": "超时"},
                        refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
                    )
                    return
                
                self.manager.debug_print(task, f"{syna_task_id[:5]}: 状态: {status} 耗时: {elapsed_time:.2f}s")
                
                if status == "finished":
                    self.manager.debug_print(task, f"{syna_task_id[:5]}: 任务完成, 耗时: {elapsed_time:.2f}s")
                    
                    result = client.get_results(syna_worker_name, syna_task_id, save_path)
                    if result:
                        self.manager.update_task(
                            task,
                            status=TaskStatus.SUCCESS,
                            stage=TaskStage.MTX,
                            results={
                                "syna_task_id": syna_task_id,
                                "save_path": save_path.as_posix(),
                            },
                            refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
                        )
                        logger.info(f"{syna_task_id[:5]} 耗时: {elapsed_time:.2f}s {save_path.as_posix()}")
                        return
                    else:
                        self.manager.debug_print(
                            task, f"{syna_task_id[:5]}: 获取结果失败"
                        )
                        self.manager.update_task(
                            task,
                            status=TaskStatus.FAILED,
                            stage=TaskStage.MTX,
                            errors={
                                "syna_task_id": syna_task_id,
                                "msg": "下载结果失败",
                            },
                            refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
                        )
                        return

                elif status == "failed":
                    self.manager.debug_print(task, f"{syna_task_id[:5]}: 任务失败")
                    self.manager.update_task(
                        task,
                        status=TaskStatus.FAILED,
                        stage=TaskStage.MTX,
                        errors={
                            "syna_task_id": syna_task_id,
                            "msg": "云端 Worker 反馈任务失败",
                        },
                        refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
                    )
                    return
                
        except Exception as e:
            self.manager.debug_print(task, f"{00000}: 提交任务失败")
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                stage=TaskStage.MTX,
                errors={"msg": str(e)},
                refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            return


QC_WORKERS = [
    MetaFilter,
    VLMCheck,
]

MTX_WORKERS = [
    SynaData,
]