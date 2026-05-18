import json

import polars as pl
from rich import print as rprint

from mtx_qa.custom.robotera.label_action import label_video_action
from mtx_qa.custom.robotera.structs import ClipInfo
from mtx_qa.utils.parallel import parallel_map

# 单视频测试
# vid_path = ""/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4", "

# act_per_sec = 1 / 1  # 每隔 x 秒描述一个动作 (采样间隔)
# frames_per_act = 3          # 每个动作间隔再均匀采样 y 帧 (帧组)

# result = label_video_action(vid_path, 1.0, 3, True)

# 多视频测试

# 参数配置
act_per_sec = 1 / 1  # 每隔 x 秒描述一个动作 (采样间隔)
frames_per_act = 1          # 每个动作间隔再均匀采样 y 帧 (帧组)

# 目录 
# src_csv = "tmp/paths/0511_sample.csv"
src_csv = "tmp/select/n7.csv"
rets_json = "tmp/n7.json" 

df = pl.read_csv(src_csv)

# 读取视频列表
clip_list = [ClipInfo.from_dict(row) for row in df.iter_rows(named=True)]
video_list = df["path"].to_list()

# copy_files(video_list, "tmp/vids")

# ret_list = []
# for vid_path in video_list:
#     ret_dict = label_video_action(vid_path, act_per_sec, frames_per_act, False)
#     if ret_dict is not None:
#         ret_list.append(ret_dict)

args = [(vid_path, act_per_sec, frames_per_act, False) for vid_path in video_list]

ret_list = parallel_map(func=label_video_action, iterable=args, num_workers=96)

ret_list.sort(key=lambda x: x['video_path'])  # 按视频路径排序

## 保存结果
with open(rets_json, "w") as f:
    json.dump(ret_list, f, indent=4)
    rprint(f"保存结果到: {rets_json}")

rprint(ret_list)

