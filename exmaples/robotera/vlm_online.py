from pathlib import Path

from rich import print as rprint

from vlm_xd.batch.label_vlm import run_vlm_batch
from vlm_xd.vlm.config import ModelID

if __name__ == "__main__":

    # 指定输入视频目录 (包含 meta.json 文件)
    src_dir = Path("/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/")

    # vid_root = Path("0427/part_001/work-122/clips/仓配物流类/")  # 具体到分类文件夹, 小批量测试用
    # vid_root = Path("0427/part_001/work-122/clips/家庭服务类/")
    # vid_root = Path("0429") 
    # vid_root = Path("0428")  # 对这个日期下所有视频标注
    # vid_root = Path("0417-0426/part_001/work-122/clips/仓配物流类/") # Jim 05020858, data/vlm/vlm_ret.20260502_093232.仓配物流类.csv
    vid_root = Path("0417-0426/part_001/work-122/clips/家庭服务类/") # Jim 05020940
    

    vid_dir = src_dir / vid_root

    # 指定输出 CSV 目录
    csv_dir = Path("data/vlm")  # 会创建 vlm_ret.xxxx.csv 和 vlm_src.xxxx.csv 文件

    stats_dict = run_vlm_batch(vid_dir, csv_dir, ModelID.LMS,4)  # 原来的 4090
    # stats_dict = run_vlm_batch(vid_dir, csv_dir, ModelID.VLLM, 12)  # 润清api

    rprint(f"总共标注 {stats_dict['total_clips']} 个视频")
    rprint(f"视频总时长: {stats_dict['total_duration_sec']:.2f} 秒, 约 {stats_dict['total_duration_hours']:.2f} 小时")
    rprint(f"标注总耗时: {stats_dict['spent_sec']:.2f} 秒, 约 {stats_dict['spent_hours']:.2f} 小时")
    rprint(f"标注总耗时 / 视频总时长 == {stats_dict['spent_sec']:.2f} / {stats_dict['total_duration_sec']:.2f} == {stats_dict['ratio']:.3f}")
