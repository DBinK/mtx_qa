from pathlib import Path

import polars as pl
from rich import print as rprint

from mtx_qa.custom.robotera.structs import ClipInfo
from mtx_qa.custom.robotera.prepare_tasks import find_clips_from_clip_path_list

df = pl.read_csv("tmp/paths/last_paths.csv")

paths = df["path"].to_list()
paths = [Path(path) for path in paths]

clip_info_list = []
for path in paths:
    clip_info = ClipInfo.from_path(path)
    clip_info_list.append(clip_info)
    # rprint(clip_info)
    
# clip_info_list = find_clips_from_clip_path_list(paths).unwrap_or([])

df_clip_info = pl.DataFrame(clip_info_list)
df_clip_info.write_csv("tmp/select/last_info.csv")
