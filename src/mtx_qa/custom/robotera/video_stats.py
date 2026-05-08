from pathlib import Path

from codetiming import Timer

from mtx_qa.media.metadata import get_video_duration
from mtx_qa.utils.files import find_files
from mtx_qa.utils.parallel import parallel_map

def count_video_duration(vid_list: list[Path]) -> float:
    """
    统计指定目录下所有视频文件的总时长
    
    Args:
        vid_path: 视频文件目录路径
        
    Returns:
        总时长（秒）
    """
    with Timer(text="多线程统计视频时长耗时: {:.4f}s"):
        duration_list = parallel_map(
            func=get_video_duration,
            iterable=vid_list,
            num_workers=120,  # 不要超过逻辑CPU核数
            use_process=False,
            show_progress=True,
        )

    duration_count = sum(duration_list)
    
    print(f"总时长: {duration_count} 秒, 约 {duration_count/3600:.2f} 小时")
    return duration_count


if __name__ == "__main__":

    # 指定输入视频目录 (包含 meta.json 文件)
    src_dir = Path("/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/")

    # vid_root = Path("0427/part_001/work-122/clips/仓配物流类/")
    # vid_root = Path("0427/part_001/work-122/clips/家庭服务类/")
    vid_root = Path("0429")

    vid_path = src_dir / vid_root

    with Timer(text="耗时: {:.4f}s"):
        print(f"正在统计视频时长，目录: {vid_path}")

        vid_list = find_files(vid_path, suffixes=(".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm"), recursive=True)

        print(f"找到 {len(vid_list)} 个视频文件")

    # 调用函数统计时长
    total_duration = count_video_duration(vid_list)