from pathlib import Path

from codetiming import Timer
from mtx_qa.custom.robotera.desc.prompt import build_messages
from mtx_qa.custom.robotera.structs import ClipInfo, ClipDesc
from mtx_qa.media.metadata import get_video_duration
from mtx_qa.media.sample import extract_frames
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import ModelID, get_config
from nonone import Result, err, ok
from rich import print as rprint


def process_single_video(
    clip: ClipInfo, 
    model_id: ModelID = ModelID.V5090
) -> Result[dict[str, object], Exception]:
    """
    处理单个视频片段：采样 -> VLM 描述 -> 翻译 -> 组装结果
    """
    vid_path = Path(clip.path)
    
    # 初始化结果模板
    res_data: dict[str, object] = {
        "src": clip.path,
        "duration_sec": clip.duration_sec,
        "clip_info": clip.info,
        "desc": "",
        "desc_cn": "",
        "task": "",
    }

    # 1. 数据准备 (采样与编码)
    with Timer(name="sample", text="[采样耗时]: {:.2f}s"):
        # 采样 3 帧，限制宽度 480
        frames = extract_frames(vid_path, max_width=480, num_frames=3)
        if not frames:
            return err(ValueError(f"无法从视频提取帧: {vid_path}"))
            
        img_b64_list = cv2_list_to_base64(frames)
        msgs = build_messages(clip.info, img_b64_list)

    # 2. VLM 推理 (英文描述与任务识别)
    chatbot = ChatBot(get_config(model_id), silent=True)
    
    with Timer(name="vlm_inference", text="[VLM 推理耗时]: {:.2f}s"):
        # 链式调用：聊天 -> 尝试解析 JSON -> 转换为 ClipLabel 对象
        res_en = (
            chatbot.chat_with_messages(msgs, json_mode=True)
            .try_and_then(ClipDesc.from_json)
        )

    if res_en.is_err():
        error_msg = f"VLM 阶段失败 ({clip.file_name}): {res_en.unwrap_err()}"
        rprint(f"❌ {error_msg}")
        return err(res_en.unwrap_err())

    label_en = res_en.unwrap()

    # 3. 辅助任务 (翻译)
    with Timer(name="translation", text="[翻译耗时]: {:.2f}s"):
        label_zh_desc = (
            chatbot.chat(f"把下面内容翻译成中文: {label_en.desc}", json_mode=False)
            .unwrap_or("翻译失败")
        )

    # 4. 组装并返回
    res_data.update({
        "desc": label_en.desc,
        "desc_cn": label_zh_desc,
        "task": label_en.task,
    })

    rprint(f"✅ {clip.file_name} 处理完成: [任务] {label_en.task}")
    return ok(res_data)


if __name__ == "__main__":
    # 测试路径
    test_path = "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_003/work-122/clips/家庭服务类/5100/72293_33144_39180.mp4"
    p = Path(test_path)

    if not p.exists():
        rprint(f"File not found: {p}")
        exit()
    
    
    clip_obj = ClipInfo(
        path=p.as_posix(),
        file_name=p.name,
        duration_sec=get_video_duration(p) or 0.0,
    )

    with Timer(name="total", text="[总任务耗时]: {:.2f}s"):
        final_res = process_single_video(clip_obj)
        rprint(final_res)



    from mtx_qa.utils.parallel import parallel_map
    
    args = [(clip_obj, ModelID.V5090)] * 999
        
    text_list = parallel_map(
        func=process_single_video,
        iterable=args, 
        num_workers=128,
        use_process=False,
        show_progress=True, 
        per_task_timeout=60,
    )
    
    rprint(text_list[:3])
    rprint(len(text_list))