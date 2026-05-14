import av
import cv2
import numpy as np
import fractions
from pathlib import Path
from typing import Iterable

from nonone import ok, err, Result, try_catch

from mtx_qa.media.metadata import AudioMeta, ContainerMeta, MediaMetadata, VideoMeta

def resize_to_min_size(frame: np.ndarray, min_size: int = 720) -> np.ndarray:
    """
    按短边等比例降采样。
    - 16:9 横屏 (1920x1080) -> 短边 1080 缩至 720，长边变成 1280 (1280x720)
    - 9:16 竖屏 (1080x1920) -> 短边 1080 缩至 720，长边变成 1280 (720x1280)
    - 4:3 老视频 (1440x1080) -> 短边 1080 缩至 720，长边变成 960 (960x720)
    """
    height, width = frame.shape[:2]
    # 获取图像的短边
    short_edge = min(height, width)

    # 只有当原图短边大于目标分辨率时才进行缩小，避免小尺寸视频被拉伸模糊
    if short_edge > min_size:
        scale = min_size / short_edge
        # 计算新尺寸并取整
        new_width = int(width * scale)
        new_height = int(height * scale)
        
        return cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_AREA)
    
    return frame


class PyAVSampler:
    def __init__(self, video_path: str | Path):
        self.video_path = Path(video_path)
        self.container = av.open(str(self.video_path))
        self.stream = self.container.streams.video[0]

    @classmethod
    def create(cls, video_path: str | Path) -> Result["PyAVSampler", Exception]:
        return try_catch(cls, video_path)

    def __enter__(self):
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object):
        self.close()
    
    def get_metadata(self) -> MediaMetadata:
        """
        获取当前已打开视频的元数据。
        直接复用 self.container 避免重复 IO。
        """
        # 1. 视频流信息
        video_meta = None
        v = self.stream
        
        fps = None
        if isinstance(v.average_rate, fractions.Fraction) and v.average_rate > 0:
            fps = round(float(v.average_rate), 2)
        
        is_vfr = False
        if v.average_rate and v.base_rate:
            if abs(float(v.average_rate) - float(v.base_rate)) > 0.1:
                is_vfr = True

        video_meta = VideoMeta(
            width=v.width,
            height=v.height,
            dar=f"{v.display_aspect_ratio.numerator}:{v.display_aspect_ratio.denominator}" if v.display_aspect_ratio else None,
            fps=fps,
            is_vfr=is_vfr,
            frame_count=v.frames if v.frames > 0 else None,
            codec=v.codec_context.name,
            pix_fmt=v.pix_fmt
        )

        # 2. 音频流信息
        audio_meta = None
        if len(self.container.streams.audio) > 0:
            a = self.container.streams.audio[0]
            audio_meta = AudioMeta(
                codec=a.codec_context.name,
                sample_rate=float(a.sample_rate) if a.sample_rate else None
            )

        # 3. 容器信息
        duration = None
        if self.container.duration is not None:
            duration = float(self.container.duration / av.time_base)

        container_meta = ContainerMeta(
            format=self.container.format.name,
            bitrate=self.container.bit_rate if self.container.bit_rate else None,
            duration=duration
        )

        return MediaMetadata(
            path=self.video_path.as_posix(),
            success=True,
            video=video_meta,
            audio=audio_meta,
            container=container_meta
        )


    def close(self) -> None:
        self.container.close()

    def _process_frame(self, frame: av.VideoFrame, min_size: int | None) -> np.ndarray:
        """内部转换逻辑：转换格式 + 降采样"""
        frame_cv2 = frame.to_ndarray(format="bgr24")
        if min_size is not None:
            frame_cv2 = resize_to_min_size(frame_cv2, min_size)
        return frame_cv2

    def get_frame_by_time(self, target_seconds: float, min_size: int | None = 720) -> Result[np.ndarray, Exception]:
        """单帧获取逻辑：通过时间戳"""
        if not isinstance(self.stream.time_base, fractions.Fraction):
            return err(TypeError("Invalid time_base"))
        
        try:
            target_pts = int(target_seconds / self.stream.time_base)
            self.container.seek(target_pts, stream=self.stream)
            for frame in self.container.decode(self.stream):
                if isinstance(frame.pts, int) and frame.pts >= target_pts:
                    return ok(self._process_frame(frame, min_size))
            return err(ValueError(f"Time {target_seconds}s out of range"))
        except Exception as e:
            return err(e)

    def get_frames_by_indices(self, indices: Iterable[int], min_size: int | None = 720) -> Result[dict[int, np.ndarray], Exception]:
        """
        批量获取：通过索引列表。
        内部会自动排序并单次遍历视频流，效率最高。
        """
        try:
            sorted_indices = sorted(list(set(indices)))
            if not sorted_indices:
                return ok({})
            
            results: dict[int, np.ndarray] = {}
            idx_iter = iter(sorted_indices)
            next_target = next(idx_iter)
            
            # 重置到起点开始遍历
            self.container.seek(0, stream=self.stream)
            
            for i, frame in enumerate(self.container.decode(self.stream)):
                if i == next_target:
                    results[i] = self._process_frame(frame, min_size)
                    try:
                        next_target = next(idx_iter)
                    except StopIteration:
                        break # 所有目标帧已抓取
                elif i > next_target:
                    # 理论上顺序遍历不会跳过，除非流损坏
                    break
            
            return ok(results)
        except Exception as e:
            return err(e)

    def get_frames_by_times(self, seconds_list: Iterable[float], min_size: int | None = 720) -> Result[dict[float, np.ndarray], Exception]:
        """
        批量获取：通过时间戳列表 (秒)。
        跳转到第一个点后顺序解码，减少 seek 次数。
        """
        if not isinstance(self.stream.time_base, fractions.Fraction):
            return err(TypeError("Invalid time_base"))

        try:
            sorted_times = sorted(list(set(seconds_list)))
            if not sorted_times:
                return ok({})

            results: dict[float, np.ndarray] = {}
            time_iter = iter(sorted_times)
            cur_target_sec = next(time_iter)
            
            # Seek 到第一个目标点
            first_pts = int(cur_target_sec / self.stream.time_base)
            self.container.seek(first_pts, stream=self.stream)
            
            for frame in self.container.decode(self.stream):
                if not isinstance(frame.pts, int): 
                    continue
                
                # 检查当前帧是否满足当前目标时间点
                cur_frame_sec = float(frame.pts * self.stream.time_base)
                if cur_frame_sec >= cur_target_sec:
                    results[cur_target_sec] = self._process_frame(frame, min_size)
                    try:
                        cur_target_sec = next(time_iter)
                    except StopIteration:
                        break
            
            return ok(results)
        except Exception as e:
            return err(e)


if __name__ == "__main__":
    from rich import print as rprint
    from codetiming import Timer

    vid_path = "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4"
    
    with Timer(text="PyAVSampler 耗时: {:.4f}s"):
        with PyAVSampler(vid_path) as sampler:
            meta = sampler.get_metadata()
            rprint(meta)

            ret = sampler.get_frame_by_time(1.0, 720)
            if ret.is_ok():
                print(ret.unwrap().shape)
            else:
                print(ret.unwrap_err())
