import time
from datetime import datetime
from pathlib import Path

import polars as pl
from nonone import Result, err, ok
from rich import print as rprint

from mtx_qa.custom.robotera.prepare_tasks import (
    ClipInfo,
    find_clips_from_csv,
    find_clips_from_vid_root,
)
from mtx_qa.custom.robotera.prompt import build_messages
from mtx_qa.custom.robotera.structs import ClipLabel
from mtx_qa.media.sample import extract_frames
from mtx_qa.utils.parallel import parallel_map
from mtx_qa.utils.recorder import CsvWriter, Recorder
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import ModelID, get_config


# 封装单次循环的函数
def process_clip(clip: ClipInfo, bot: ChatBot, rec: Recorder) -> Result[dict, Exception]:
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
    frame_list = extract_frames(clip.path, max_width=480, num_frames=3)
    b64_list = cv2_list_to_base64(frame_list)
    messages = build_messages(clip.info, b64_list)

    # --- 核心：英文描述 (链式获取 + 解析) ---
    res_en = (
        bot.chat_with_messages(messages, json_mode=True)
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
        rec.record(csv_item)  # 添加失败信息（包含路径和失败描述）
        return err(res_en.unwrap_err())
    
    label_en = res_en.unwrap()

    # --- 旁支：中文翻译 (链式 + 默认值) ---
    label_zh_desc = (
        bot.chat(f"把下面内容翻译成中文: {label_en.desc}", json_mode=False)
        # .inspect(rprint)  # 调试语句
        .unwrap_or("翻译成中文失败")
    )

    # --- 组装结果 ---
    csv_item.update({
        "desc": label_en.desc,
        "desc_cn": label_zh_desc,
        "task": label_en.task,
    })
    
    rec.record(csv_item)  # 记录最终结果（成功或部分失败）
    
    rprint(f"{clip.file_name}: '{label_en.task}'")
    # rprint(csv_item)
    return ok(csv_item)


def _run_vlm_batch_core(
    clips_list: list,
    output_dir: Path,
    model_id: ModelID,
    num_workers: int,
    timeout_per_task: int,
    source_name: str,  # 用于生成文件名，如 vid_dir.stem 或 csv_input_path.stem
):
    """
    VLM 批处理的核心逻辑（与输入源无关）
    """
    # 创建 ChatBot
    # bot = ChatBot(get_config(model_id), silent=False)
    bot = ChatBot(get_config(model_id), silent=True)

    # 创建 CSV 记录器
    suffix = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_ret_path = output_dir / f"vlm_ret.{suffix}.{source_name}.csv"
    csv_writer = CsvWriter(fieldnames=["src", "duration_sec", "clip_info", "desc", "desc_cn", "task", "timestamp"])
    rec = Recorder(csv_ret_path, writer=csv_writer, auto_timestamp=True)

    print(f"找到 {len(clips_list)} 个视频片段")

    csv_src_path = output_dir / f"vlm_src.{suffix}.{source_name}.csv"
    df = pl.DataFrame([clip._asdict() for clip in clips_list])
    df.write_csv(csv_src_path)

    total_duration_sec = float(df["duration_sec"].sum())
    print(f"准备标注 {len(clips_list)} 个视频, 总时长: {total_duration_sec} 秒, 约 {total_duration_sec/3600:.2f} 小时")

    # 处理所有 clips
    start = time.time()
    args = [(clip, bot, rec) for clip in clips_list]
    parallel_map(
        func=process_clip,
        iterable=args,
        num_workers=num_workers,
        show_progress=True,
        per_task_timeout=timeout_per_task,
    )
    end = time.time()
    spent_sec = end - start

    rec.close()

    return {
        "total_clips": len(clips_list),
        "total_duration_sec": total_duration_sec,
        "total_duration_hours": total_duration_sec / 3600,
        "spent_sec": spent_sec,
        "spent_hours": spent_sec / 3600,
        "ratio": spent_sec / total_duration_sec if total_duration_sec > 0 else 0
    }


def run_vlm_batch(
    vid_dir: str | Path,
    csv_dir: str | Path = "data/vlm",
    model_id: ModelID = ModelID.LMS,
    num_workers: int = 4,
    timeout_per_task: int = 60,
):
    """
    执行 VLM 批处理任务（从视频目录）
    """
    vid_dir = Path(vid_dir)
    csv_dir = Path(csv_dir)
    clips_list = find_clips_from_vid_root(vid_dir).unwrap_or([])
    return _run_vlm_batch_core(
        clips_list=clips_list,
        output_dir=csv_dir,
        model_id=model_id,
        num_workers=num_workers,
        timeout_per_task=timeout_per_task,
        source_name=vid_dir.stem,
    )


def run_vlm_batch_from_csv(
    csv_input_path: str | Path,
    csv_output_dir: str | Path = "data/vlm",
    model_id: ModelID = ModelID.LMS,
    num_workers: int = 4,
    timeout_per_task: int = 60,
):
    """
    执行 VLM 批处理任务（从 CSV 文件）
    """
    csv_input_path = Path(csv_input_path)
    csv_output_dir = Path(csv_output_dir)
    clips_list = find_clips_from_csv(csv_input_path).unwrap_or([])
    return _run_vlm_batch_core(
        clips_list=clips_list,
        output_dir=csv_output_dir,
        model_id=model_id,
        num_workers=num_workers,
        timeout_per_task=timeout_per_task,
        source_name=csv_input_path.stem,
    )


if __name__ == "__main__":
    # 指定输入视频目录 (包含 meta.json 文件)
    src_dir = Path("/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/")

    vid_root = Path("0427/part_001/work-122/clips/仓配物流类/")
    # vid_root = Path("0427/part_001/work-122/clips/家庭服务类/")
    # vid_root = Path("0427/part_001/work-122/clips/")
    # vid_root = Path("0429")
    vid_dir = src_dir / vid_root

    run_vlm_batch(vid_dir)