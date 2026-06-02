
from pathlib import Path

from rich import print as rprint

from mtx_qa.s3.client import MinioClient
from mtx_qa.utils.maths import uniform_sample
from mtx_qa.utils.parallel import parallel_map
from mtx_qa.utils.recorder import JsonlWriter, Recorder
from mtx_qa.utils.files import make_mirror_path

def download_file(download_path: str | Path, s3_path: str | Path, recorder: Recorder):
    success = mc.download_file(download_path, s3_path)
    result = {
        "download_path": str(download_path),
        "s3_path": str(s3_path),
        "success": success
    }
    recorder.record(result)
    return result
    
# batch = "b7_260420"
# batch = "b8_260427"
# batch = "b9_260504"
# batch = "b10_260511"
# batch = "b0_260302"
# batch = "b11_260518"
# batch = "b12_260525"
batch = "b13_260601"

bucket = "synadata-source-wlcb"
prefix = f"datasets/yubobang/{batch}/"

# prefix = "datasets/yubobang.bak/yubobang/"

print(f"从 {prefix} 获取文件列表中, 可能耗时较久, 请稍候")

mc = MinioClient()
paths = mc.list_files(
    prefix=prefix,
    recursive=True,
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
for s3_path in sample_paths:
    download_path = make_mirror_path(s3_path, prefix, target_dir)
    args.append((download_path, s3_path, recorder))

# rprint(args[:3])
# input("请按回车确认开始下载...")

results = parallel_map(
    func=download_file,
    iterable=args,
    num_workers=16,
    use_process=False,
    show_progress=True,
    per_task_timeout=1,
)