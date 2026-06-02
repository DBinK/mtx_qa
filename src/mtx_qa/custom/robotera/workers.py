
from pathlib import Path

import json_repair
from nonone import Result, err, ok
from rich import print as rprint
from codetiming import Timer
from rich.console import Console

from mtx_qa.custom.robotera.desc.prompt import build_messages
from mtx_qa.custom.robotera.structs import ClipInfo, ClipDesc

from mtx_qa.db.manager import TaskManager
from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.db.worker import StageWorker
from mtx_qa.media.sample import extract_frames
# from mtx_qa.utils.log import logger
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import ModelID, get_config


from mtx_qa.utils.rlog import logger


from mtx_qa.s3.client import MinioClient, Buckets

con = Console()
rlog = con.log

class VLMLabel(StageWorker):
    manager: TaskManager
    stage = TaskStage.VLM

    def process(self, task: BatchTask):        
        # 读取参数
        params  = task.task_params[TaskStage.VLM]
        clip = ClipInfo.from_dict(params["clip_dict"])

        # 采样图片
        vid_path = Path(clip.path)
        max_width = params.get("max_width", 720)
        num_frames = params.get("num_frames", None) 
        interval_sec = params.get("interval_sec", None)

        # 注: num_frames / interval_sec 这两个参数只能二选一
        assert num_frames or interval_sec, "num_frames interval_sec 必须指定一个参数"
        assert not (num_frames and interval_sec), "num_frames interval_sec 不能同时指定"   

        # with Timer(text=f"S3下载+视频抽帧用时: {{:0.2f}} sec - {vid_path.name}"):
        img_cv2_list = extract_frames(
            vid_path,
            max_width=max_width,
            num_frames=num_frames,
            interval_sec=interval_sec,
        )
            
        img_b64_list = cv2_list_to_base64(img_cv2_list)
        msgs = build_messages(clip.info, img_b64_list)

        # 发送消息给 VLM
        model_id = params["model_id"]
        config = get_config(model_id)
        chatbot = ChatBot(config, silent=True)

        # 初始化结果字段
        result = {
            "src": clip.path,
            # "clip_info": clip.to_dict(),
            "task": "",     # 占位，后续填充
            "desc": "",     # 占位，后续填充
            "desc_cn": "",  # 占位，后续填充
        }
        
        # --- 核心：英文描述 (链式获取 + 解析) ---
        
        # with Timer(text=f"VLM回复用时: {{:0.2f}} sec - {Path(task.file_path).name}", logger=rlog):
        res_str = chatbot.chat_with_messages(msgs, json_mode=True)
        
        if res_str.is_err():
            rprint(f"❌ 获取英文描述失败 ({clip.file_name}): {res_str.unwrap_err()}")
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                results=result,
                errors={"msg": res_str.unwrap_err()},
                refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            return err(res_str.unwrap_err())
    
        # 解析结果到 ClipDesc
        res_dict= res_str.try_and_then(json_repair.loads)
        if res_dict.is_err() or not isinstance(res_dict.unwrap(), dict):
            rprint(f"❌ 获取英文描述失败 ({clip.file_name}): {res_dict.unwrap_err()}")
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                results=result,
                errors={"msg": res_dict.unwrap_err()},
                refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            return err(res_dict.unwrap_err())
            
        res_dict_value = res_dict.unwrap()
        assert isinstance(res_dict_value, dict), f"Expected dict, got {type(res_dict_value)}"
        label_en = ClipDesc.from_dict(res_dict_value)
        # rprint(label_en)

        # --- 旁支：中文翻译 (链式 + 默认值) ---
        # label_zh_desc = (
        #     chatbot.chat(f"把下面内容翻译成中文: {label_en.desc}", json_mode=False)
        #     .unwrap_or("")
        # )
        label_zh_desc = ""

        # --- 组装结果 ---
        result.update({
            "desc": label_en.desc,
            "desc_cn": label_zh_desc,
            "task": label_en.task,
        })

        # with Timer(text=f"更新到数据库用时: {{:0.2f}} sec - {Path(task.file_path).name}", logger=cprint):
        self.manager.update_task(
            task,
            status=TaskStatus.SUCCESS,
            results=result,
            refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
        )
        
        logger.info(f"{clip.file_name}: '{label_en.task}'")
        # rlog(f"{clip.file_name}: '{label_en.task}'")
        
        return ok(result)


class S3Download(StageWorker):
    
    manager: TaskManager
    stage = TaskStage.S3D
    
    def process(self, task: BatchTask):    
        try:    
            result = {}
            # 读取参数
            params  = task.task_params[TaskStage.S3D]

            # 采样图片
            download_path = params["file_path"]
            object_name = params["object_name"]
            bucket_name = params["bucket_name"]
            
            mc = MinioClient()
            ret = mc.download_file(download_path, object_name, bucket_name)
            
            if ret:
                result = {"success": ret, "path": download_path}
                self.manager.update_task(
                    task,
                    status=TaskStatus.SUCCESS,
                    results=result,
                    refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
                )
                return ok(result)
            else:
                msg = f"{download_path}下载失败"
                self.manager.update_task(
                    task,
                    status=TaskStatus.FAILED,
                    errors={"msg": msg},
                    refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
                )
                return err(msg)
            
        except Exception as e:
            msg = f"下载失败 {e}"
            self.manager.update_task(
                task,
                status=TaskStatus.FAILED,
                errors={"msg": msg},
                refresh=False,  # 后续不用 task 了, 跳过刷新可以减小耗时
            )
            return err(msg)