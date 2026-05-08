
from pathlib import Path

from nonone import Result, err, ok
from rich import print as rprint

from mtx_qa.custom.robotera.structs import ClipInfo, ClipLabel
from mtx_qa.media.metadata import get_video_duration
from mtx_qa.media.sample import extract_frames
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import ModelID, get_config
from mtx_qa.custom.robotera.prompt import build_messages

from codetiming import Timer

def process_single_video(clip: ClipInfo) -> Result[dict, Exception]:
    """ 处理单个视频片段 """
    csv_item = {
        "src": clip.path,
        "duration_sec": clip.duration_sec,
        "clip_info": clip.info,
        "desc": "",     # 占位，后续填充
        "desc_cn": "",  # 占位，后续填充
        "task": "",     # 占位，后续填充
    }
            
    # --- 数据准备 ---
    with Timer(name="sample", text="总耗时: {:.2f}s"):
        img_cv2_list = extract_frames(clip.path, max_width=480, num_frames=3)
        img_b64_list = cv2_list_to_base64(img_cv2_list)
        msgs = build_messages(clip.info, img_b64_list)

    # 发送消息
    # chatbot = ChatBot(get_config(ModelID.ALIYUN), silent=True)
    chatbot = ChatBot(get_config(ModelID.V5090), silent=False)
    ret_chat = chatbot.chat_with_messages(msgs, True)
    rprint(ret_chat)

    # --- 核心：英文描述 (链式获取 + 解析) ---
    with Timer(name="res_en", text="总耗时: {:.2f}s"):
        res_en = (
            chatbot.chat_with_messages(msgs, json_mode=True)
            .try_and_then(ClipLabel.from_json)
        )

    if res_en.is_err():  # 关键短路点，手动检查
        rprint(f"❌ 英文阶段失败 ({clip.file_name}): {res_en.unwrap_err()}")
        csv_item.update({  # 记录失败信息，便于后续分析
            "desc": "英文阶段失败",
            "desc_cn": "英文阶段失败",
            "task": "英文阶段失败",
        })
        rprint(f"{clip.file_name}: 处理失败")

        # rec.record(csv_item)  # 添加失败信息（包含路径和失败描述）

        return err(res_en.unwrap_err())

    label_en = res_en.unwrap()

    # --- 旁支：中文翻译 (链式 + 默认值) ---
    
    with Timer(name="label_zh_desc", text="总耗时: {:.2f}s"):
        label_zh_desc = (
            chatbot.chat(f"把下面内容翻译成中文: {label_en.desc}", json_mode=False)
            # .inspect(rprint)  # 调试语句
            .unwrap_or("翻译成中文失败")
        )

    # --- 组装结果 ---
    csv_item.update({
        "desc": label_en.desc,
        "desc_cn": label_zh_desc,
        "task": label_en.task,
    })

    # rec.record(csv_item)  # 记录最终结果（成功或部分失败）

    rprint(f"{clip.file_name}: '{label_en.task}'")
    # rprint(csv_item)
    return ok(csv_item)


if __name__ == "__main__":
    
    video_path = "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_003/work-122/clips/家庭服务类/5100/72293_33144_39180.mp4"
    video_path = Path(video_path)

    clip = ClipInfo(
        path=video_path.as_posix(),
        file_name=video_path.name,
        duration_sec=get_video_duration(video_path) or 0.0,
    )

    with Timer(name="total", text="总耗时: {:.2f}s"):
        csv_item = process_single_video(clip)
        rprint(csv_item)
