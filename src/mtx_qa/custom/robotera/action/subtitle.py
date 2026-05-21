
from mtx_qa.media.executor import CmdResult
from pathlib import Path
import subprocess
from rich import print as rprint
from pysubs2 import SSAEvent, SSAFile, make_time

from mtx_qa.media.executor import run_ffmpeg_sync
from mtx_qa.s3.client import MinioClient


def action_to_sub(action_dict: dict, format: str = "srt", save_path: str | Path | None = None) -> str:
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

        text = f"{start_sec:.2f}-{end_sec:.2f}--{action_text}"

        event = SSAEvent(start=start_ms, end=end_ms, text=text)
        subs.append(event)

    if save_path:
        subs.save(save_path)  # 会依照文件后缀名自动转换格式

    return subs.to_string(format_=format)


def add_subtitle_to_video(
    subtitle_str: str,
    video_path: str | Path,
    output_path: str | Path | None = None,
    verbose: bool = True,
) -> CmdResult:
    """使用 FFmpeg 将字幕嵌入视频，支持安全覆盖原文件。"""
    video_p = Path(video_path)
    
    # 区分输出路径，若是原地覆盖则生成带有 _temp 后缀的临时路径
    if output_path is None or output_path == video_path:
        out_p = video_p.with_name(f"{video_p.stem}_temp{video_p.suffix}")
    else:
        out_p = Path(output_path)

    subtitle_bytes = subtitle_str.encode("utf-8")

    cmd = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-loglevel", "error",
        "-i", str(video_p),
        "-i", "pipe:0",
        "-c:v", "copy",
        "-c:a", "copy",
        "-c:s", "mov_text",
        "-metadata:s:s:0", "language=eng",
        str(out_p)
    ]

    result = run_ffmpeg_sync(cmd, verbose, subtitle_bytes)

    # 只有当用户期望覆盖原文件且执行成功时，才执行替换操作
    if (output_path is None or output_path == video_path) and result.success:
        out_p.replace(video_p)

    return result



if __name__ == "__main__":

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
    sub_vid_path = vid_path
    sub_vtt_path = vid_path.with_suffix(".vtt")

    is_downloaded = mc.download_file(vid_path, s3_path)
    if not is_downloaded:
        rprint(f"下载文件 {vid_path} 失败，程序退出")
        exit(1)

    vtt_str = action_to_sub(action_dict, save_path=sub_vtt_path)
    rprint(vtt_str)

    result = add_subtitle_to_video(vtt_str, vid_path, sub_vid_path)
    rprint(result)