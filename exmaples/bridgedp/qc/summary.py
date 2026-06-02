
from collections.abc import Sequence
from pathlib import Path

from rich import print as rprint
from fnd import match_filter

from mtx_qa.custom.bridgedp.scene_registry import SceneFolder, map_paths_to_scene

from mtx_qa.s3.client import Buckets, MinioClient
from mtx_qa.utils.files import Path_list
from mtx_qa.utils.recorder import DebugWriter, Recorder, CsvWriter
from mtx_qa.utils.parallel import parallel_map


SEC_PER_FILE = 20  # 预估每个视频包含的时长

FILE_TO_HOUR = SEC_PER_FILE / 60 / 60  # 每个文件转换为小时的系数
HOUR_TO_FILE = 1 / FILE_TO_HOUR  # 描小时转换为文件的系数

def summary_single_scene(bucket: str, scene_prefix: str | Path):
    # 提取批次ID和场景ID
    scene_prefix = Path(scene_prefix)
    batch_id = scene_prefix.parent.name  # 批次ID
    
    batch_num = batch_id.split("_")[0][1:]  # 提取编号 1
    batch_date = batch_id.split("_")[1]  # 提取日期 260309
    scene = map_paths_to_scene([scene_prefix])[scene_prefix]  # 提取场景名称
    
    # 列出所有文件
    mc = MinioClient()
    vid_paths = mc.list_files(scene_prefix, Buckets(bucket), recursive=True)
    
    # 过滤出视频文件
    # filtered_paths = []
    # for path in vid_paths:
    #     if match_filter(path, {"mp4"}):
    #         filtered_paths.append(path)
    # len_vid_paths = len(filtered_paths)
    
    # 统计视频文件数量
    len_vid_paths = len(vid_paths)
    scene_summary = {
        "batch_num": batch_num,
        "batch_date": batch_date,
        "scene": scene,
        "file_count": len_vid_paths,
        "estimated_hours": len_vid_paths * FILE_TO_HOUR,
        "scene_path": str(scene_prefix),
    }
    return scene_summary


def summary_multi_scene(bucket: str, scene_paths: Sequence[str | Path]):
    args = [(bucket, path) for path in scene_paths]
    summary = parallel_map(summary_single_scene, args, num_workers=999, show_progress=True)
    return summary


def summary_a_batch(bucket: str, batch_prefix: str | Path, csv_path: str | Path | None = None):
    # 提取批次ID
    batch_prefix = Path(batch_prefix)
    batch_id = batch_prefix.name  # 批次ID
    
    # 列出所有场景目录
    mc = MinioClient()
    scene_paths = mc.list_files(batch_prefix, Buckets(bucket), recursive=False)
    scene_paths = Path_list(scene_paths)
    rprint(f"开始统计 {batch_id} 的场景目录 {bucket}")
    rprint(scene_paths)

    # 并行统计所有场景目录
    batch_summary = summary_multi_scene(bucket, scene_paths)
    batch_summary.sort(key=lambda x: x["scene_path"])

    # 初始化记录器
    if csv_path is not None:
        with Recorder(csv_path, CsvWriter(), auto_timestamp=True) as recorder:    
            for scene_summary in batch_summary:
                recorder.record(scene_summary, verbose=True)  # 写入记录
                
    return batch_summary  # 返回统计结果


def summary_all_batches(bucket: str, provider_prefix: str | Path, csv_path: str | Path | None = None):
    # 提取提供商ID
    provider_prefix = Path(provider_prefix)
    provider_id = provider_prefix.name  # 提供商ID
    
    # 列出所有批次目录
    mc = MinioClient()
    batch_paths = mc.list_files(provider_prefix, Buckets(bucket), recursive=False)
    rprint(f"开始统计 {provider_id} 所有批次")
    rprint(batch_paths)
    
    # 列出所有场景目录
    scene_paths = []
    for batch_prefix in batch_paths:
        batch_scenes = mc.list_files(batch_prefix, Buckets(bucket), recursive=False)
        scene_paths.extend(batch_scenes)
        
    scene_paths = Path_list(scene_paths)
    rprint(f"开始统计 {provider_id} 所有场景目录 {bucket}")
    rprint(scene_paths)

    # 并行统计所有场景目录
    batch_summary = summary_multi_scene(bucket, scene_paths)
    batch_summary.sort(key=lambda x: x["scene_path"])

    # 初始化记录器
    if csv_path is not None:
        with Recorder(csv_path, CsvWriter(), auto_timestamp=True) as recorder:    
            for scene_summary in batch_summary:
                recorder.record(scene_summary, verbose=True)  # 写入记录
                
    return batch_summary  # 返回统计结果


if __name__ == "__main__":
    # batch_id = "b3_260323"
    # batch_id = "b7_260420"
    # batch_id = "b8_260427"
    # batch_id = "b9_260504"
    # batch_id = "b10_260511"
    # batch_id = "b11_260518"
    batch_id = "b12_260525"
    # batch_id = "b13_260601"

    bucket = "synadata-source-wlcb"
    batch_prefix = f"datasets/yubobang/{batch_id}/"
    csv_path = f"data/summary/{batch_id}_summary.csv"
    # csv_path = None
    
    summary = summary_a_batch(bucket, batch_prefix, csv_path)
    rprint(summary)
    rprint(csv_path)
    

    # provider_id = "yubobang"
    # bucket = "synadata-source-wlcb"
    # provider_prefix = f"datasets/{provider_id}"
    # csv_path = f"data/summary/{provider_id}_summary.csv"
    # # csv_path = None
    
    # provider_summary = summary_all_batches(bucket, provider_prefix, csv_path)
    # rprint(provider_summary)