from pathlib import Path

from rich import print as rprint

from mtx_qa.custom.robotera.prepare_tasks import find_clips_from_vid_root
from mtx_qa.custom.robotera.structs import ClipInfo
from mtx_qa.db.schema import TaskStage
from mtx_qa.utils.recorder import CsvWriter, Recorder
from mtx_qa.vlm.config import ModelID


def build_clip_csv(vid_dir: Path, csv_file: Path):
    # 示例：使用 CSV 写入器
    csv_writer = CsvWriter(fieldnames=ClipInfo.get_keys())
    recorder = Recorder(csv_file, writer=csv_writer)

    # 获取所有视频片段信息
    clips_list: list[ClipInfo] = find_clips_from_vid_root(vid_dir).unwrap_or([])
    rprint(f"从 {vid_dir.name} 找到 {len(clips_list)} 个视频片段")
    rprint("取几个视频片段: ")
    rprint(clips_list[:1])

    file_paths: list[Path] = []
    for clip in clips_list:
        file_paths.append(Path(clip.path))
        recorder.record(clip.to_dict())

    recorder.close()

    rprint(f"数据已保存到 CSV {csv_file}")
    
if __name__ == "__main__":
    # 指定输入视频目录 (包含 meta.json 文件)
    src_dir = Path("/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202605/")

    # vid_root = "0501"  # 20436
    # vid_root = "0502"  # 
    # vid_root = "0503"  # 10142 个片段
    # vid_root = "0504"  # 138 个片段
    # vid_root = "0505"  # 2134 个片段
    # vid_root = "0506" 
    # vid_root = "0507"  
    # vid_root = "0508"
    # vid_root = "0509" 
    # vid_root = "0510" 
    # vid_root = "0511"
    vid_root = "0512"
    # vid_root = "0513"
    # vid_root = "0514"
    

    # src_dir = Path("/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/")
    # vid_root = Path("0417-0426") 
    # vid_root = Path("0430") 

    vid_dir = src_dir / vid_root

    csv_file = Path(f"tmp/clip_info/{vid_root}.csv")

    build_clip_csv(vid_dir, csv_file)