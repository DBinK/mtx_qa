import json

from pathlib import Path

from rich import print as rprint
from codetiming import Timer


input_path = "tmp/action/n30_info.json"
output_path = "tmp/action/n30_info.json"

input_path = "tmp/action/n30_noinfo.json"
output_path = "tmp/action/n30_noinfo.json"

# 因为是并发运行, 生成的记录不会严格按照文件路径顺序排列
# 有时候需要连续查看某部分的记录时可以用这个脚本

with Timer(description="json 排序 {:0.4f} sec"):
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 缺失 video_path 的放最后
    sorted_data = sorted(
        data,
        key=lambda x: Path(x.get("video_path", "\uffff")),
    )

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(sorted_data, f, ensure_ascii=False, indent=2)