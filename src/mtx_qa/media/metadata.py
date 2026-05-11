import json
import subprocess
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel

# 视频元数据模型
class VideoMeta(BaseModel):
    width: Optional[int] = None
    height: Optional[int] = None
    dar: Optional[str] = None
    fps: Optional[float] = None
    is_vfr: Optional[bool] = None
    frame_count: Optional[int] = None
    codec: Optional[str] = None
    pix_fmt: Optional[str] = None

# 音频元数据模型
class AudioMeta(BaseModel):
    codec: Optional[str] = None
    sample_rate: Optional[float] = None

# 容器元数据模型
class ContainerMeta(BaseModel):
    format: Optional[str] = None
    bitrate: Optional[int] = None
    duration: Optional[float] = None

# 整体媒体信息模型
class MediaMetadata(BaseModel):
    path: str
    success: bool
    error: Optional[str] = None
    video: Optional[VideoMeta] = None
    audio: Optional[AudioMeta] = None
    container: Optional[ContainerMeta] = None

# 过滤规则模型
class FilterRules(BaseModel):
    min_fps: Optional[float] = None
    min_width: Optional[int] = None
    min_height: Optional[int] = None
    min_duration: Optional[float] = None
    max_duration: Optional[float] = None

# 定义过滤结果模型
class FilterResult(BaseModel):
    passed: bool
    path: str
    issues: List[str] = []   # 简短标识，用于统计
    reasons: List[str] = []  # 详细描述，用于展示给用户
    # meta: MediaMetadata


def get_video_fps(input_path: str | Path) -> float | None:
    meta = get_video_metadata(input_path)
    return meta.video.fps if meta.success and meta.video else None

def get_video_duration(input_path: str | Path) -> float | None:
    meta = get_video_metadata(input_path)
    return meta.container.duration if meta.success and meta.container else None

def get_video_frame_count(input_path: str | Path) -> int | None:
    meta = get_video_metadata(input_path)
    return meta.video.frame_count if meta.success and meta.video else None

def get_video_metadata(input_path: str | Path) -> MediaMetadata:
    """
    使用 ffprobe 读取视频元信息
    返回使用 Pydantic 封装的详细视频/音频/容器元数据
    """
    def parse_fps(s: str) -> float:
        num, den = s.split("/")
        return float(num) / float(den) if den != "0" else 0.0

    input_path = Path(input_path)

    # 使用 ffprobe 获取全部流信息（视频、音频、字幕等）
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_streams",
        "-show_format",
        "-print_format", "json",
        input_path.as_posix()
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0 or not result.stdout:
        return MediaMetadata(
            path=input_path.as_posix(),
            success=False,
            error=result.stderr.strip()
        )
    
    try:
        info: dict = json.loads(result.stdout)
    except json.JSONDecodeError:
        return MediaMetadata(
            path=input_path.as_posix(),
            success=False,
            error="ffprobe 输出 JSON 解析错误"
        )
    
    # 找到视频流和音频流
    video_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)

    video_meta = None
    if video_stream:
        r_fps_str = video_stream.get("r_frame_rate", "0/1")
        avg_fps_str = video_stream.get("avg_frame_rate", "0/1")
        r_fps = parse_fps(r_fps_str)
        avg_fps = parse_fps(avg_fps_str)
        
        is_vfr = False
        if r_fps > 0 and avg_fps > 0:
            if abs(r_fps - avg_fps) / r_fps > 0.01: # 浮点容差
                is_vfr = True

        nb_frames = video_stream.get("nb_frames")
        
        # 组装视频信息
        video_meta = VideoMeta(
            width=video_stream.get("width"),
            height=video_stream.get("height"),
            dar=video_stream.get("display_aspect_ratio"),
            fps=round(avg_fps, 2) if avg_fps > 0 else None,
            is_vfr=is_vfr,
            frame_count=int(nb_frames) if nb_frames else None,
            codec=video_stream.get("codec_name"),
            pix_fmt=video_stream.get("pix_fmt")
        )

    audio_meta = None
    if audio_stream:
        sample_rate_str = audio_stream.get("sample_rate")
        # 组装音频信息
        audio_meta = AudioMeta(
            codec=audio_stream.get("codec_name"),
            sample_rate=float(sample_rate_str) if sample_rate_str else None
        )

    # 容器级信息
    format_meta: dict = info.get("format", {})
    bit_rate_str = format_meta.get("bit_rate")
    duration_str = format_meta.get("duration")
    
    container_meta = ContainerMeta(
        format=format_meta.get("format_name"),
        bitrate=int(bit_rate_str) if bit_rate_str else None,
        duration=float(duration_str) if duration_str else None
    )

    return MediaMetadata(
        path=input_path.as_posix(),
        success=True,
        video=video_meta,
        audio=audio_meta,
        container=container_meta
    )


def check_video_rules(meta: MediaMetadata, rules: FilterRules) -> tuple[bool, list[str], list[str]]:
    """
    根据规则校验视频元数据
    返回 (是否通过, 详细原因列表, 问题标识列表)
    """
    reasons = []
    issues = []

    if not meta.success:
        reasons.append(f"元数据解析失败: {meta.error}")
        issues.append("meta_error")
        return False, issues, reasons
        
    if not meta.video or not meta.container:
        reasons.append("缺失视频流或容器基础信息")
        issues.append("missing_streams")
        return False, issues, reasons

    if rules.min_fps is not None:
        if meta.video.fps is None or meta.video.fps < rules.min_fps:
            reasons.append(f"帧率不达标 (当前: {meta.video.fps}, 要求: >= {rules.min_fps})")
            issues.append("low_fps")

    if rules.min_width is not None:
        if meta.video.width is None or meta.video.width < rules.min_width:
            reasons.append(f"宽度不达标 (当前: {meta.video.width}, 要求: >= {rules.min_width})")
            issues.append("low_width")

    if rules.min_height is not None:
        if meta.video.height is None or meta.video.height < rules.min_height:
            reasons.append(f"高度不达标 (当前: {meta.video.height}, 要求: >= {rules.min_height})")
            issues.append("low_height")

    if rules.min_duration is not None:
        if meta.container.duration is None or meta.container.duration < rules.min_duration:
            reasons.append(f"时长过短 (当前: {meta.container.duration}s, 要求: >= {rules.min_duration}s)")
            issues.append("short_duration")

    if rules.max_duration is not None:
        if meta.container.duration is None or meta.container.duration > rules.max_duration:
            reasons.append(f"时长过长 (当前: {meta.container.duration}s, 要求: <= {rules.max_duration}s)")
            issues.append("long_duration")

    return len(reasons) == 0, issues, reasons


def video_filter(input_path: str | Path, rules: dict | FilterRules) -> FilterResult:
    """
    通过路径过滤视频，集成元数据提取和规则校验
    """
    # 格式化规则和路径
    if isinstance(rules, dict):
        rules = FilterRules(**rules)

    input_path = Path(input_path)
    input_path_str = input_path.as_posix()

    # 获取视频元数据
    meta = get_video_metadata(input_path)
    
    # 调用核心校验逻辑
    is_passed, issues, reasons = check_video_rules(meta, rules)

    return FilterResult(
        path=input_path_str, 
        passed=is_passed, 
        issues=issues,
        reasons=reasons,
        # meta=meta
    )


if __name__ == "__main__":
    from rich import print

    # input_path = "tmp/211a8f41a865_c012.mp4"
    
    # # 获取元数据并打印
    # meta = get_video_metadata(input_path)
    # print(meta)

    # # 测试过滤规则
    # rules = FilterRules(min_width=720, min_height=720)

    # result = video_filter(input_path, rules)

    # print(result)

    from mtx_qa.utils.files import find_files

    SUFFIXES = [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm"]
    filter_rules = FilterRules(min_width=720, min_height=720, min_duration=4.9, max_duration=21.1)

    root_dir = "tmp/sbp"
    video_list = find_files(root_dir, SUFFIXES)

    # for video_path in video_list:
    #     # meta = get_video_metadata(video_path)
    #     # print(meta)

    #     result = video_filter(video_path, filter_rules)
    #     print(result)


    def extract_input_paths(jsonl_path: str) -> List[Path]:
        """
        读取 JSONL 文件，提取所有 input_path 并返回 Path 对象列表。
        
        Args:
            jsonl_path: JSONL 文件路径
            
        Returns:
            包含所有 input_path 的 Path 对象列表
        """
        paths = []
        source = Path(jsonl_path)
        
        if not source.exists():
            raise FileNotFoundError(f"文件不存在: {jsonl_path}")
            
        with open(source, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    # 获取 input_path，如果存在则转换为 Path 对象
                    if 'input_path' in data:
                        paths.append(Path(data['input_path']))
                except json.JSONDecodeError:
                    # 跳过解析错误的行
                    continue
                    
        return paths

    paths = extract_input_paths("/home/clicko/motion_qc/tmp/yubobang/sample/b4_260330.jsonl")

    filter_rules = FilterRules(min_width=720, min_height=720, min_duration=4.9, max_duration=21.1)

    meta_ret = Path("tmp/yubobang/sample/b4_260330.meta.jsonl")

    for video_path in paths:
        # meta = get_video_metadata(video_path)
        # print(meta)

        result: FilterResult = video_filter(video_path, filter_rules)
        
        ret = result.model_dump_json()
        with meta_ret.open('a', encoding='utf-8') as f:
            f.write(ret + '\n')

        print(ret)
