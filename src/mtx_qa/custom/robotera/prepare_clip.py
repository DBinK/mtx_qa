import json
from pathlib import Path
from rich import print as rprint
from rich.progress import track

import polars as pl
import orjson

from nonone import ok, err, Result

from mtx_qa.utils.files import find_files, find_files_parallel
from mtx_qa.utils.parallel import parallel_map
from mtx_qa.custom.robotera.structs import ClipInfo


# === 底层工具函数 ===

def from_csv_read_vid_paths(csv_path: Path) -> Result[list[Path], str]:
    """从 CSV 文件读取视频片段路径列表"""
    clip_list: list[Path] = []

    try:
        df = pl.read_csv(csv_path)
        clip_list = [Path(row["source_path"]) for row in df.to_dicts()]
    except Exception as e:
        return err(f"读取 CSV 文件 {csv_path} 错误: {e}")

    return ok(clip_list)


def from_vid_path_find_meta_path(vid_path: Path | str) -> Result[Path, str]:
    """根据视频片段路径找到对应的 meta.json 文件路径"""
    vid_path = Path(vid_path)
    current_dir = vid_path.parent
    while True:
        meta_path = current_dir / "meta.json"
        if meta_path.exists():
            return ok(meta_path)
        if current_dir == current_dir.parent:  # 已经到达根目录
            break
        current_dir = current_dir.parent
    return err(f"未找到 {vid_path} 对应的 meta.json 文件")


def from_vid_path_list_find_meta_path_list(vid_list: list[Path]) -> Result[list[Path], str]:
    """根据视频片段路径列表找到对应的 meta.json 文件路径列表"""
    meta_list: list[Path] = []
    for vid_path in track(vid_list, description="查找 meta.json 文件..."):
        res = from_vid_path_find_meta_path(vid_path)
        if res.is_ok():
            meta_list.append(res.unwrap())
        else:
            rprint(f"❌ {vid_path}: {res.unwrap_err()}")
    return ok(meta_list)


# === 核心处理函数 ===
def from_meta_list_read_clip_info_list(meta_path_list: list[Path]) -> Result[list[ClipInfo], str]:
    """从 meta.json 文件路径列表中提取 ClipInfo 列表（容忍单个文件失败）"""
    def _process_single_meta(meta_path: Path) -> tuple[Path, list[ClipInfo]]:
        """单文件处理逻辑抽取，方便并行调用"""
        try:
            data: dict = orjson.loads(meta_path.read_bytes())
            
            current_root = meta_path.parent.absolute()
            clips: list = data.get("clips", [])
            if isinstance(clips, list):
                return meta_path, [ClipInfo.from_dict_with_root(clip, current_root) for clip in clips]
        
        except Exception as e:
            rprint(f"❌ 处理文件 {meta_path} 失败: {e}")
        return meta_path, []

    results = parallel_map(
        _process_single_meta,
        meta_path_list,
        num_workers=None,
        use_process=False,
        show_progress=True,
    )

    clip_list = []
    error_count = 0
    error_meta_path_list = []
    
    for meta_path, clips in results:
        if clips:
            clip_list.extend(clips)
        else:
            error_count += 1
            error_meta_path_list.append(meta_path)

    # 即使有错误，只要有一个 clip 就算成功
    if not clip_list:
        return err(f"所有 {len(meta_path_list)} 个 meta 文件均未能提取有效 ClipInfo")
    
    if error_count > 0:
        rprint(f"⚠️ 共有 {error_count} 个 meta 文件处理失败，已跳过")
        rprint(f"失败的 meta 文件: {error_meta_path_list}")
    
    return ok(clip_list)


def filter_clip_info_list_by_vid_paths(clip_info_list: list[ClipInfo], vid_path_list: list[Path]):
    """从视频片段路径列表中提取 ClipInfo 时, 去除多扫出来的的 ClipInfo"""
    clip_path_set = set(vid_path_list)
    filter_clip_info_list = [clip for clip in clip_info_list if (Path(clip.path) in clip_path_set)]
    filter_clip_info_list = list(set(filter_clip_info_list))  # 去重
    return ok(filter_clip_info_list)

# === 高层组合函数 ===

def find_clips_from_csv(csv_path: Path) -> Result[list[ClipInfo], str]:
    """从 CSV 文件中读取视频片段信息"""
    return (
        from_csv_read_vid_paths(csv_path)
        .and_then(from_vid_path_list_find_meta_path_list)
        .and_then(from_meta_list_read_clip_info_list)
    )


def find_clips_from_vid_root(vid_root: Path) -> Result[list[ClipInfo], str]:
    """从视频根目录中扫描所有 meta.json 文件并提取 ClipInfo"""
    # meta_path_list = find_files(vid_root, include=("meta.json",), recursive=True)
    meta_path_list = find_files_parallel(vid_root, include=("meta.json",), recursive=True)
    return from_meta_list_read_clip_info_list(meta_path_list)


def find_clips_from_vid_path_list(vid_path_list: list[Path]) -> Result[list[ClipInfo], str]:
    """从视频片段路径列表中提取 ClipInfo"""
    ret = from_vid_path_list_find_meta_path_list(vid_path_list).and_then(
        from_meta_list_read_clip_info_list
    )
    if ret.is_err():
        return ret
    filter_ret = filter_clip_info_list_by_vid_paths(ret.unwrap(), vid_path_list)
    return filter_ret

# 单文件查询函数
def find_clip_info_from_vid_path(vid_path: str | Path) -> Result[ClipInfo, Exception]:
    vid_path = Path(vid_path)
    meta_path = vid_path.parent / "meta.json"
    if not meta_path.exists():
        rprint(f"{meta_path} 不存在")
        return err(FileNotFoundError(f"{meta_path} 不存在"))
    
    try:
        data: dict = orjson.loads(meta_path.read_bytes())

        clips: list[dict] = data.get("clips", [])
        
        for clip in clips:
            is_match = vid_path.name in clip.get("local_path", "")
            # rprint(f"目标: /{clip_path.name}, 当前: {clip.get('local_path', '')}, 匹配: {is_match}")
            # breakpoint()
            
            if is_match:
                current_root = meta_path.parent.absolute()
                clip_info = ClipInfo.from_dict_with_root(clip, current_root)
                
                return ok(clip_info)
            
        # 循环结束后没有找到匹配项
        error_msg = f"未在 {meta_path} 中找到匹配 {vid_path.name} 的 clip 条目"
        rprint(error_msg)
        return err(ValueError(error_msg))
    
    except Exception as e:
        rprint(f"❌ 处理文件 {meta_path} 失败: {e}")
        return err(e)

def build_lite_clips_from_vid_path_list(vid_path_list: list[Path]):
    # 使用视频路径组装 ClipInfo (无预标注信息, 仅路径和视频时长)
    return [ClipInfo.from_path_lite(vid_path) for vid_path in vid_path_list]
    
    

# === 主程序入口 ===
if __name__ == "__main__":

    # vid_root = Path("data/housework")
    
    # clips_list = find_clips_from_vid_root(vid_root).unwrap_or([])

    # rprint(clips_list)

    # for clip in clips_list:
    #     rprint(clip.to_prompt())

    # csv_path = Path("/home/ubuntu/Synadata_dev/summer/0417-0429_data_by_task_labels/xd_40hrs_selection/flexible_garment_folding.csv")
    # meta_list = find_clips_from_csv(csv_path).unwrap_or([])
    # rprint(meta_list[:5])

    # csv_path = Path("/home/ubuntu/Synadata_dev/summer/0417-0429_data_by_task_labels/xd_40hrs_selection/flexible_garment_folding.csv")
    # meta_list = find_clips_from_csv(csv_path).unwrap_or([])
    # rprint(meta_list[:5])

    vid_path = "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4"
    ret = find_clip_info_from_vid_path(vid_path)
    if ret.is_ok():
        rprint(ret.unwrap())