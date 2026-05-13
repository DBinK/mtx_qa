
from rich import print as rprint

from mtx_qa.custom.bridgedp.scene_registry import SceneFolder, map_paths_to_scene

from mtx_qa.s3.client import create_minio_client
from mtx_qa.s3.match import dump_s3_list
from mtx_qa.utils.files import Path_list


batch = "b7_260420"
# batch = "b8_260427"
# batch = "b9_260504"

bucket = "synadata-source-wlcb"
prefix = f"datasets/yubobang/{batch}/"


s3 = create_minio_client()

paths = dump_s3_list(
    client=s3,
    bucket=bucket,
    prefix=prefix,
    recursive=False,
)

paths = [
    "datasets/yubobang/b7_260420/daodi_7",
    "datasets/yubobang/b7_260420/zhiti_7",
    "datasets/yubobang/b7_260420/zhuaqu",
    "datasets/yubobang/b7_260420/asdu",
]
paths = Path_list(paths)

rprint(paths)

scenes_dict = map_paths_to_scene(paths)
rprint(scenes_dict)
