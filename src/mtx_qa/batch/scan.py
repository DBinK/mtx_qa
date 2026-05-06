import json
from pathlib import Path
from typing import NamedTuple
from rich import print as rprint

from nonone import ok, err, Result

from mtx_qa.utils.files import find_files

class ClipInfo(NamedTuple):
    path: str
    file_name: str
    scenario: str
    environment: str
    task_label: str
    subtask_label: str

    @classmethod
    def from_dict(cls, d: dict, root_path: Path) -> "ClipInfo":
        """
        在类方法中统一处理路径拼接
        """
        file_name = d.get("file_name", "")
        full_path = (root_path / file_name).as_posix()
        
        return cls(
            path=full_path,
            file_name=file_name,
            scenario=d.get("scenario", ""),
            environment=d.get("environment", ""),
            task_label=d.get("task_label", ""),
            subtask_label=d.get("subtask_label", "")
        )

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "file_name": self.file_name,
            "scenario": self.scenario,
            "environment": self.environment,
            "task_label": self.task_label,
            "subtask_label": self.subtask_label
        }
    
    def to_prompt(self) -> str:
        cilp_dict = self.to_dict()
        cilp_dict.pop("path")
        cilp_dict.pop("file_name")
        clip_info_str = json.dumps(cilp_dict, ensure_ascii=False)
        return clip_info_str

    @property
    def info(self) -> str:
        return self.to_prompt()

def find_clips(vid_root: Path) -> Result[list[ClipInfo], str]:
    meta_path_list = find_files(vid_root, include=("meta.json",), recursive=True)

    clip_list: list[ClipInfo] = []

    for meta_path in meta_path_list:
        meta_path = Path(meta_path)
        try:
            with meta_path.open("r", encoding="utf-8") as f:
                data: dict = json.load(f)
            
            current_root = meta_path.parent.absolute()  # 预先获取当前 meta 所在的绝对路径根目录
            
            clips: list = data.get("clips", [])
            if not isinstance(clips, list):
                continue
                
            clip_list.extend(
                ClipInfo.from_dict(clip, current_root) for clip in clips
            )
            
        except (json.JSONDecodeError, OSError) as e:
            print(f"处理文件 {meta_path} 失败: {e}")
            return err(f"处理文件 {meta_path} 错误: {e}")

    return ok(clip_list)


if __name__ == "__main__":

    vid_root = Path("data/housework")
    
    clips_list = find_clips(vid_root).unwrap_or([])

    rprint(clips_list)

    for clip in clips_list:
        rprint(clip.to_prompt())