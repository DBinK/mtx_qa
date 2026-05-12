
from rich import print as rprint

from mtx_qa.s3.client import create_minio_client
from mtx_qa.s3.download import download_video_files
from mtx_qa.s3.match import dump_s3_list
from mtx_qa.utils.maths import uniform_sample
from mtx_qa.utils.parallel import parallel_map
from mtx_qa.utils.recorder import JsonlWriter, Recorder
from mtx_qa.utils.files import make_mirror_path

# batch = "b7_260420"
# batch = "b8_260427"
batch = "b9_260504"

bucket = "synadata-source-wlcb"
prefix = f"datasets/yubobang/{batch}/"

print(f"从 {prefix} 获取文件列表中, 可能耗时较久, 请稍候")
paths = dump_s3_list(
    client=create_minio_client(),
    bucket=bucket,
    prefix=prefix,
    # out_csv="./data/s3_list.csv",
)
rprint(paths[:3])
print(f"此处数据数量: {len(paths)}")

sample_paths = uniform_sample(paths, 0.1)
print(f"采样后数量: {len(sample_paths)}")


input("请按回车确认开始下载...")

target_dir = f"/data/source/yubobang/{batch}/"
jsonl_path = "tmp/download.jsonl"
recorder = Recorder(jsonl_path, writer=JsonlWriter(), auto_timestamp=True)

args = []
for path in sample_paths:
    download_path = make_mirror_path(path, prefix, target_dir)
    args.append((bucket, path, download_path, recorder))

# rprint(args[:3])
# input("请按回车确认开始下载...")

results = parallel_map(
    func=download_video_files,
    iterable=args,
    num_workers=16,
    use_process=False,
    show_progress=True,
    per_task_timeout=1,
)