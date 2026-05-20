import json
from pathlib import Path

import polars as pl
from rich import print as rprint

from mtx_qa.custom.robotera.label_action import label_video_action
from mtx_qa.custom.robotera.label_desc import label_video_desc
from mtx_qa.custom.robotera.prepare_tasks import find_clip_info_from_clip_path
from mtx_qa.utils.parallel import parallel_map
from mtx_qa.vlm.config import ModelID 

def index_to_sec(index: int, sec_per_action: int, frames_per_action: int):
    return index * sec_per_action / frames_per_action  

def trans_action_dict(action_dict: dict, sec_per_action: int, frames_per_action: int):
    return {
        f"{index_to_sec(idx, sec_per_action, frames_per_action):.2f}": v 
        for idx, v in enumerate(action_dict.values())
    }


def label_action_only(
    vid_path: str, model_id: ModelID, max_width=640, sec_per_action=1, frames_per_action=2, translate=False
):
        
    # 获取视频信息
    ret_clip_info = find_clip_info_from_clip_path(vid_path)
    if ret_clip_info.is_err():
        rprint(f"❌ 从路径 {vid_path} 提取 ClipInfo 失败: {ret_clip_info.unwrap_err()}")
        return None
    clip_info = ret_clip_info.unwrap()
    
    # 初始化结果字典
    ret_dict = {
        "name": Path(vid_path).name,
        "video_path": vid_path,
        "sec_per_action": sec_per_action,
        "frames_per_action": frames_per_action,
    }

    # 动作标注
    action_dict = label_video_action(
        vid_path=vid_path,
        clip_info=clip_info,
        model_id=model_id,
        max_width=max_width,
        sec_per_action=sec_per_action,  # 每隔 x 秒描述一个动作 (采样间隔)
        frames_per_action=frames_per_action,  # 每个动作间隔再均匀采样 y 帧 (帧组)
        ext_prompt="",
        translate=translate,
    )
    if action_dict is None:
        return None

    # 转换动作索引的数字键值为时间键值
    actions_with_time = trans_action_dict(action_dict, sec_per_action, frames_per_action)
    # 合并结果
    ret_dict.update(actions_with_time)
    # rprint(ret_dict)

    return ret_dict


def label_desc_and_action(
    vid_path: str, model_id: ModelID, max_width=640, sec_per_action=1, frames_per_action=2, translate=False
):
    # 获取视频信息
    ret_clip_info = find_clip_info_from_clip_path(vid_path)
    if ret_clip_info.is_err():
        rprint(f"❌ 从路径 {vid_path} 提取 ClipInfo 失败: {ret_clip_info.unwrap_err()}")
        return None
    clip_info = ret_clip_info.unwrap()
    
    # 初始化结果字典
    ret_dict = {
        "name": Path(vid_path).name,
        "video_path": vid_path,
        "sec_per_action": sec_per_action,
        "frames_per_action": frames_per_action,
    }
    
    # 动作描述
    desc_dict = label_video_desc(
        vid_path=vid_path,
        model_id=model_id,
        max_width=max_width,
        num_frames=5,        # 每个视频帧数
        translate=translate,
    )
    if desc_dict is None:
        return None
    
    # 组装扩展提示, 包含视频信息和动作描述
    ext_prompt = f"下面是一些预标注信息: {clip_info.to_dict_without_path()} \n {desc_dict}"
    # rprint(ext_prompt)
    # breakpoint()

    # 动作标注
    action_dict = label_video_action(
        vid_path=vid_path,
        clip_info=clip_info,
        model_id=model_id,
        max_width=max_width,
        sec_per_action=sec_per_action,      # 每隔 x 秒描述一个动作 (采样间隔)
        frames_per_action=frames_per_action,     # 每个动作间隔再均匀采样 y 帧 (帧组)
        ext_prompt=ext_prompt,
        translate=translate,
    )
    if action_dict is None:
        return None
    
    # 转换动作索引的数字键值为时间键值
    actions_with_time = trans_action_dict(action_dict, sec_per_action, frames_per_action)
    
    # 合并结果
    ret_dict.update(desc_dict)
    ret_dict.update(actions_with_time)
    
    # rprint(ret_dict)
    
    return ret_dict


# 目录 
# src_csv = "tmp/paths/0511_sample.csv"
# src_csv = "tmp/select/n7.csv"
src_csv = "tmp/select/n78.csv"
# src_csv = "tmp/select/n5.csv"

rets_json = f"tmp/{Path(src_csv).stem}_nodesc.json" 

# 运行参数
# model_id = ModelID.ALIYUN
# model_id = ModelID.GO
# model_id = ModelID.VLLM
model_id = ModelID.V5090
max_width = 640
translate = True

# 读取视频列表
df = pl.read_csv(src_csv)
video_list = df["path"].to_list()

# 参数配置
args = [(vid_path, model_id, max_width, translate) for vid_path in video_list]

# ret_list = parallel_map(func=label_desc_and_action, iterable=args, num_workers=96, show_progress=True)
ret_list = parallel_map(func=label_action_only, iterable=args, num_workers=96, show_progress=True)

ret_list.sort(key=lambda x: x.get("name", "\uffff"))  # 按视频 name 排序

## 保存结果
with open(rets_json, "w") as f:
    json.dump(ret_list, f, indent=4, ensure_ascii=False)
    rprint(f"保存结果到: {rets_json}")

rprint(ret_list)

