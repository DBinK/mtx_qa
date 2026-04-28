import json
from pathlib import Path
from typing import NamedTuple
from rich import print as rprint

from mtx_qa.utils.files import find_files


class ClipInfo(NamedTuple):
    path: str
    file_name: str
    scenario: str
    environment: str
    task_label: str
    subtask_label: str

    @classmethod
    def from_dict(cls, d: dict) -> "ClipInfo":
        # 这种方式可以在实例化前进行数据清洗或格式化
        return cls(
            path=d.get("path", ""),
            file_name=d.get("file_name", ""),
            scenario=d.get("scenario", ""),
            environment=d.get("environment", ""),
            task_label=d.get("task_label", ""),
            subtask_label=d.get("subtask_label", "")
        )


root = "data/housework"
suffixes = (".json",)
include = ("meta.json",)

meta_path_list = find_files(
    root,
    suffixes,
    recursive=True,
)

rprint(meta_path_list)

meta_dict_list = []
for meta_path in meta_path_list:
    meta_dict: dict = json.load(open(meta_path))
    meta_dict.update({"meta_root": meta_path.parent.absolute().as_posix()})
    meta_dict_list.append(meta_dict)

rprint(meta_dict_list[0])

clip_list = []
for meta_dict in meta_dict_list:
    for clip in meta_dict.get("clips", {}):
        clip: dict
        meta_root = Path(meta_dict.get("meta_root", ""))
        file_name = Path(clip.get("file_name", ""))
        file_path = meta_root / file_name
        clip_list.append(
            ClipInfo(
                path=file_path.as_posix(),
                file_name=clip.get("file_name", ""),
                scenario = clip.get("scenario", ""),
                environment = clip.get("environment", ""),
                task_label = clip.get("task_label", ""),
                subtask_label = clip.get("subtask_label", ""),
            )
        )

rprint(clip_list)