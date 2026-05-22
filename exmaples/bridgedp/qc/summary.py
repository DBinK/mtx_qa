
from pathlib import Path

from rich import print as rprint
from fnd import match_filter

from mtx_qa.custom.bridgedp.scene_registry import SceneFolder, map_paths_to_scene

from mtx_qa.s3.client import MinioClient
from mtx_qa.utils.files import Path_list
from mtx_qa.utils.recorder import Recorder, CsvWriter


batch = "b7_260420"
# batch = "b8_260427"
# batch = "b9_260504"

bucket = "synadata-source-wlcb"
prefix = f"datasets/yubobang/{batch}/"


mc = MinioClient()

paths = mc.list_files(prefix, recursive=False)
# paths = [
#     "datasets/yubobang/b7_260420/daodi_7",
#     "datasets/yubobang/b7_260420/zhiti_7",
#     "datasets/yubobang/b7_260420/zhuaqu",
#     "datasets/yubobang/b7_260420/asdu",
# ]
paths = Path_list(paths)

rprint(paths)

scenes_dict = map_paths_to_scene(paths)
# rprint(scenes_dict)

csv_path = Path(f"data/summary/{batch}_summary.csv")
csv_writer = CsvWriter(["batch_id", "scene", "file_count", "estimated_hours", "path"])
recorder = Recorder(csv_path, csv_writer, auto_timestamp=True)

SEC_PER_FILE = 20  # 预估每个视频包含的时长

FILE_TO_HOUR = SEC_PER_FILE / 60 * 60  # 每个文件转换为小时的系数
HOUR_TO_FILE = 1 / FILE_TO_HOUR  # 描小时转换为文件的系数

summary = []
for path, scene in scenes_dict.items():
    rprint(path, scene)
    sub_paths = mc.list_files(path, recursive=True)
    len_sub_paths = len(sub_paths)
    sub_summary = {
        "batch_id": batch,
        "scene": scene,
        "file_count": len_sub_paths,
        "estimated_hours": len_sub_paths * FILE_TO_HOUR,
        "path": path,
    }
    summary.append(sub_summary)
    recorder.record(sub_summary)

