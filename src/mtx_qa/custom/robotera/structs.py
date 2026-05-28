from dataclasses import asdict
from dataclasses import dataclass
import json
from pathlib import Path
from typing import NamedTuple



class ClipInfo(NamedTuple):
    path: str
    file_name: str
    duration_sec: float
    scenario: str = ""
    environment: str = ""
    task_label: str = ""
    subtask_label: str = ""

    @classmethod
    def from_dict_with_root(cls, d: dict, root_path: Path) -> "ClipInfo":
        """
        在类方法中统一处理路径拼接
        """
        file_name = d.get("file_name", "")
        full_path = (root_path / file_name).as_posix()
        
        return cls(
            path=full_path,
            file_name=file_name,
            duration_sec=float(d.get("clip_duration_ms", 0.0)) / 1000.0,  # 转换为秒
            scenario=d.get("scenario", ""),
            environment=d.get("environment", ""),
            task_label=d.get("task_label", ""),
            subtask_label=d.get("subtask_label", "")
        )

    @classmethod
    def get_keys(cls) -> list[str]:  # 生成一个空的ClipInfo对象，获取其键名
        return list(cls("", "", 0.0)._asdict().keys()) 
    
    @classmethod
    def from_dict(cls, d: dict) -> "ClipInfo":
        """
        从字典中创建ClipInfo对象
        """
        return cls(**d)

    def to_dict(self) -> dict:
        return self._asdict()

    def to_dict_without_path(self) -> dict:
        clip_dict = self.to_dict()
        clip_dict.pop("path")
        clip_dict.pop("file_name")
        return clip_dict
    
    def to_prompt(self) -> str:
        clip_dict = self.to_dict()
        clip_dict.pop("path")
        clip_dict.pop("file_name")
        clip_info_str = json.dumps(clip_dict, ensure_ascii=False)
        return clip_info_str

    @property
    def info(self) -> str:
        return self.to_prompt()

    def to_csv_row(self) -> str:
        return f"{self.file_name},{self.duration_sec},{self.scenario},{self.environment},{self.task_label},{self.subtask_label}"

    @classmethod
    def from_json(cls, json_str: str) -> "ClipInfo":
        return cls.from_dict(json.loads(json_str))
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_path(cls, path: str | Path) -> "ClipInfo":
        # 延迟导入以避免循环导入
        from mtx_qa.custom.robotera.prepare_clip import find_clip_info_from_vid_path
        return find_clip_info_from_vid_path(path).unwrap_or(cls("", "", 0.0))
        # return find_clip_info_from_clip_path(path).expect(f"未找到路径为{path}的ClipInfo")
    
    
    @classmethod
    def from_path_lite(cls, path: str | Path) -> "ClipInfo":
        # 仅包含路径和视频时长, 其他信息为空
        # from mtx_qa.media.metadata import get_video_duration
        path = Path(path)
        # duration_sec = get_video_duration(path) or 0.0
        duration_sec = 0.0
        return cls(path.as_posix(), path.name, duration_sec)


@dataclass
class ClipDesc():
    task: str = ""
    desc: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "ClipDesc":
        return cls(**d)
    
    @classmethod
    def from_json(cls, json_str: str) -> "ClipDesc":
        return cls.from_dict(json.loads(json_str))
    
    def to_dict(self) -> dict:
        return asdict(self)
    