
from mtx_qa.media.executor import CmdResult
from pathlib import Path
import subprocess
from rich import print as rprint
from pysubs2 import SSAEvent, SSAFile, make_time

from mtx_qa.media.executor import run_ffmpeg_sync
from mtx_qa.s3.client import MinioClient


def action_to_srt(action_dict: dict) -> str:
    """将动作时间戳字典转换为 WebVTT 格式的字符串。"""
    subs = SSAFile()

    actions = action_dict.get("actions", [])
    for item in actions:
        if not isinstance(item, dict):
            continue

        start_sec = float(item.get("start_sec", 0.0))
        end_sec = float(item.get("end_sec", 0.0))
        action_text = str(item.get("action", ""))

        # 将秒数转换为 pysubs2 内部使用的毫秒数
        start_ms = make_time(ms=int(start_sec * 1000))
        end_ms = make_time(ms=int(end_sec * 1000))

        event = SSAEvent(start=start_ms, end=end_ms, text=action_text)
        subs.append(event)

    return subs.to_string(format_="srt")


# 示例：内存字符串字幕直接嵌入 MP4
def add_subtitle_to_video(
    subtitle_str: str,
    video_path: str | Path,
    output_path: str | Path | None = None,
    verbose=True,
) -> CmdResult:
    video_path = str(video_path)
    output_path = str(output_path) if output_path else video_path
    subtitle_bytes = subtitle_str.encode("utf-8")

    cmd = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-loglevel", "error",
        "-i", video_path,
        "-i", "pipe:0",
        "-c:v", "copy",
        "-c:a", "copy",
        "-c:s", "mov_text",
        "-metadata:s:s:0", "language=eng",
        output_path
    ]  # fmt: skip

    return run_ffmpeg_sync(cmd, verbose, subtitle_bytes)


action_dict = {
    "actions": [
        {
            "start_sec": 0.0,
            "end_sec": 1.2,
            "action": "reach for bottle cap with right hand",
        },
        {
            "start_sec": 1.2,
            "end_sec": 3.5,
            "action": "place bottle cap on left bottle with right hand",
        },
        {
            "start_sec": 3.6,
            "end_sec": 4.8,
            "action": "pick up second bottle cap with right hand",
        },
        {
            "start_sec": 4.9,
            "end_sec": 7.0,
            "action": "place bottle cap on right bottle with right hand",
        },
    ],
}

mc = MinioClient()

s3_path = Path("test/n78/013c0ae7.mp4")
vid_path = Path("tmp/action/n78/013c0ae7.mp4")
sub_path = vid_path.with_suffix(".sub.mp4")

is_downloaded = mc.download_file(vid_path, s3_path)
if not is_downloaded:
    rprint(f"下载文件 {vid_path} 失败，程序退出")
    exit(1)

vtt_str = action_to_srt(action_dict)
rprint(vtt_str)

result = add_subtitle_to_video(vtt_str, vid_path, sub_path)
rprint(result)