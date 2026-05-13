import subprocess
from pathlib import Path

import cv2
import numpy as np
from rich import print

from mtx_qa.media.metadata import get_video_metadata


# 保存采样帧
def _save_frames(frames: list[cv2.Mat], output_dir: Path):
    if frames is None:
        return
    
    output_dir.mkdir(parents=True, exist_ok=True)  # 确保输出目录存在

    total_frames = len(frames)
    digits = len(str(total_frames))
    # for i, frame in tqdm(enumerate(frames), total=len(frames), desc="保存采样帧"):
    for i, frame in enumerate(frames):                 # {i:0{digits}d} 是动态补充文件名前导零
        cv2.imwrite(str(output_dir / f"{output_dir.stem}_sp{i:0{digits}d}.jpg"), frame)
        
    return output_dir

def extract_frames(
    input_path: str | Path,
    output_dir: str | Path | None = None,
    *,
    only_key_frames: bool = False,  
    max_width: int = 720,
    interval_sec: float | None = None,
    num_frames: int | None = None
) -> list[cv2.typing.MatLike]:
    """
    抽帧到 cv2.Mat 列表

    Args:
    - input_path: 输入视频路径
    - output_dir: 输出目录, 为空则不输出
    - only_key_frames: 是否只抽关键帧, 默认为 False, 仅适用于长视频且对抽帧时间准确度要求不高
    - max_width: 最大宽度
    - interval_sec: 按时间间隔抽帧
    - num_frames: 按需要的帧数抽帧

    Returns:
    - list[np.ndarray] (cv2.Mat)
    
    """
    input_path = Path(input_path)

    meta = get_video_metadata(input_path)

    src_w = meta.video.width if meta.video else None
    src_h = meta.video.height if meta.video else None

    duration = meta.container.duration if meta.container else None

    if src_w is None or src_h is None:
        raise ValueError(f"视频宽高信息缺失: {meta.model_dump()}")

    fps_expr = None

    if interval_sec is not None:
        if interval_sec <= 0:
            raise ValueError(f"interval_sec 必须大于 0: {input_path}")
        fps_expr = f"1/{interval_sec}"

    elif num_frames is not None:
        if duration is None or duration <= 0:
            raise ValueError(f"视频时长无效，无法均匀抽帧: {input_path}")
        fps_expr = f"{num_frames / duration}"
    
    else:
        raise ValueError(f"num_frames 和 interval_sec 参数必须且只能指定一个: {input_path}")

    if fps_expr is None:  # 确保 fps_expr 不为 None
        raise ValueError(f"无法计算帧率表达式: {input_path}")

    # 计算缩放后的尺寸, 使用精确的浮点计算，然后确保高度为偶数
    width = min(max_width, src_w)
    height = int(round(src_h * width / src_w))
    height = height // 2 * 2  # 确保为偶数，与FFmpeg的-2行为一致

    base_cmd = [
        "ffmpeg",
        "-nostdin",
        "-loglevel", "error",
    ]
    
    if only_key_frames:   # 条件性添加 only_key_frames 参数
        base_cmd.extend(["-skip_frame", "nokey"])
    
    base_cmd.extend([
        "-i", str(input_path),
        "-vf", f"fps={fps_expr},scale={width}:{height}",        
        # "-vf", f"fps={fps_expr},scale='min({max_width},iw)':-2",
        "-vsync", "vfr",
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-threads", "1",
        "-"
    ])

    pipe = subprocess.Popen(
        base_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=0,
    )

    if pipe.stdout is None:
        raise RuntimeError(f"ffmpeg stdout is not piped: {input_path}")

    frame_size = width * height * 3
    frames = []

    # 确保读取完整 frame
    def read_exact(stream, size):
        buf = bytearray(size)
        view = memoryview(buf)
        pos = 0

        while pos < size:
            n = stream.readinto(view[pos:])
            if n == 0:
                return None
            pos += n

        return buf

    while True:
        raw = read_exact(pipe.stdout, frame_size)
        if raw is None:
            break

        frame = np.frombuffer(raw, np.uint8).reshape((height, width, 3))
        frames.append(frame)

    pipe.wait()

    if output_dir is not None:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        _save_frames(frames, output_dir)

    return frames

def chunked(data: list, size: int) -> list[list]:
    return [
        data[i:i + size]
        for i in range(0, len(data), size)
    ]

if __name__ == "__main__":

    from rich import print as rprint
    from codetiming import Timer

    # input_path = r"tmp\Dance11_3 8\Dance11.mp4"
    # input_path = r"dataset\gg_boom\BV1Eb4y1F7ie_scenes\BV1Eb4y1F7ie_004_05s.mp4"
    # input_path = r"tmp\demo\01\抖音202635-043551.mp4"
    # input_path = r"tmp\demo\01\抖音202635-444707.mp4"
    # meta = get_video_metadata(input_path)
    # print(meta)
    
    # with Timer("sample_video_average_ffmpeg"):
    #     # sample_video_average_ffmpeg(input_path,10)
    #     output_dir = r"tmp\demo\抖音202635-043551.o"
    #     for i in range(10):  # 抽 n 次
    #         sample_video_ffmpeg(input_path, output_dir, interval_sec=1.0)
    
    # with Timer("sample_video_ffmpeg"):
    #     output_dir = r"tmp\demo\抖音202635-043551.o"
    #     for i in range(1):  # 抽 n 次
    #         frames = extract_frames(input_path, output_dir, max_width=640, interval_sec=0.1)
    #         print(len(frames))

    # with Timer("sample_video_ffmpeg"):
    #     frames = extract_frames(
    #         input_path=input_path,  # 输入视频路径
    #         max_width=640,  # 最大宽度
    #         interval_sec=1.0,  # 抽帧间隔
    #     )
    #     print(len(frames))

    vid_path = "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4"
    
    meta = get_video_metadata(vid_path)
    duration = meta.container.duration if meta.container else None

    if duration is None or duration <= 0:
        rprint(meta)
        raise ValueError(f"视频时长无效，无法均匀抽帧: {vid_path}")

    act_per_sec = 1 / 3  # 动作间隔
    frames_per_act = 3       # 每个动作抽多少帧

    interval_sec = act_per_sec / frames_per_act
    # hz = 1 / interval_sec
    # rprint(f"{hz} Hz")

    frames = extract_frames(vid_path, max_width=640, interval_sec=interval_sec)
    totol_frames = len(frames)

    frames_idx = list(range(totol_frames))

    idx_chunks = chunked(frames_idx, frames_per_act)
    rprint(len(idx_chunks))
    rprint(idx_chunks)
    
    frames_chunks = [] 
    for idx_chunk in idx_chunks:
       frames_chunks.append(
           [frames[i] for i in idx_chunk]
       )
    
    # rprint(frames_chunks)
    
    