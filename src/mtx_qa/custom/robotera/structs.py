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
    def from_dict(cls, d: dict) -> "ClipInfo":
        """
        从字典中创建ClipInfo对象
        """
        return cls(**d)

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "file_name": self.file_name,
            "duration_sec": self.duration_sec,
            "scenario": self.scenario,
            "environment": self.environment,
            "task_label": self.task_label,
            "subtask_label": self.subtask_label
        }
    
    def to_prompt(self) -> str:
        clip_dict = self.to_dict()
        clip_dict.pop("path")
        clip_dict.pop("file_name")
        clip_info_str = json.dumps(clip_dict, ensure_ascii=False, indent=4)
        return clip_info_str

    @property
    def info(self) -> str:
        return self.to_prompt()

    def to_csv_row(self) -> str:
        return f"{self.file_name},{self.duration_sec},{self.scenario},{self.environment},{self.task_label},{self.subtask_label}"

    @classmethod
    def from_json(cls, json_str: str) -> "ClipInfo":
        return cls.from_dict(json.loads(json_str))


@dataclass
class ClipLabel():
    task: str = ""
    desc: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "ClipLabel":
        return cls(**d)
    
    @classmethod
    def from_json(cls, json_str: str) -> "ClipLabel":
        return cls.from_dict(json.loads(json_str))
