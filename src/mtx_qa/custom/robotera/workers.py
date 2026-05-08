from datetime import datetime
from pathlib import Path

from nonone import Result, err, ok
from rich import print as rprint

from mtx_qa.custom.robotera.prompt import build_messages
from mtx_qa.custom.robotera.structs import ClipInfo, ClipLabel

from mtx_qa.db.schema import BatchTask, TaskStage, TaskStatus
from mtx_qa.db.workers import StageWorker
from mtx_qa.media.sample import extract_frames
from mtx_qa.utils.log import logger
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import ModelID, get_config


class VLMLabel(StageWorker):

    stage = TaskStage.VLM

    def process(self, task: BatchTask):        
        # 读取参数
        params  = task.task_params[TaskStage.VLM]
        clip = ClipInfo.from_dict(params["clip_dict"])

        # 采样图片
        max_width = params.get("max_width", 720)
        num_frames = params.get("num_frames", None) 
        interval_sec = params.get("interval_sec", None)

        # 注: num_frames / interval_sec 这两个参数只能二选一
        assert num_frames or interval_sec, "num_frames interval_sec 必须指定一个参数"
        assert not (num_frames and interval_sec), "num_frames interval_sec 不能同时指定"   

        img_cv2_list = extract_frames(
            clip.path,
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
        ret_chat = chatbot.chat_with_messages(msgs)
        rprint(ret_chat)

        # 初始化结果字段
        result = {
            "src": clip.path,
            "duration_sec": clip.duration_sec,
            "clip_info": clip.info,
            "desc": "",     # 占位，后续填充
            "desc_cn": "",  # 占位，后续填充
            "task": "",     # 占位，后续填充
        }
             
        # --- 核心：英文描述 (链式获取 + 解析) ---
        res_en = (
            chatbot.chat_with_messages(msgs, json_mode=True)
            .try_and_then(ClipLabel.from_json)
        )

        if res_en.is_err():  # 关键短路点，手动检查
            rprint(f"❌ 英文阶段失败 ({clip.file_name}): {res_en.unwrap_err()}")
            self.manager.update_task(
                task,
                status=TaskStatus.RETRY,
                results=result,
                errors={"msg": res_en.unwrap_err()},
            )
            return err(res_en.unwrap_err())

        label_en = res_en.unwrap()

        # --- 旁支：中文翻译 (链式 + 默认值) ---
        label_zh_desc = (
            chatbot.chat(f"把下面内容翻译成中文: {label_en.desc}", json_mode=False)
            # .inspect(rprint)  # 调试语句
            .unwrap_or("")
        )

        # --- 组装结果 ---
        result.update({
            "desc": label_en.desc,
            "desc_cn": label_zh_desc,
            "task": label_en.task,
        })

        self.manager.update_task(
            task,
            status=TaskStatus.SUCCESS,
            results=result,
        )
        rprint(f"{clip.file_name}: '{label_en.task}'")

        return ok(result)

