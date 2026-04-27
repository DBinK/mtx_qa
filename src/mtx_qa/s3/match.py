from pathlib import Path
from minio import Minio
import csv

import polars as pl

def dump_s3_list(client: Minio , bucket: str, prefix: str, out_csv: str | Path, recursive: bool) -> list[Path]:
    """ 获取 S3 列表并保存到 CSV """
    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)  # 确保目录存在

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "path"])

        paths: list[Path] = []
        for obj in client.list_objects(bucket, prefix=prefix, recursive=recursive):
            path = obj.object_name
            assert path is not None
            path = Path(path)
            name = path.stem
            writer.writerow([name, path])
            paths.append(path)

    print(f"{len(paths)} files dumped to {out_csv}")

    return paths

def match_paths_by_name(
    left_csv: str | Path,
    right_csv: str | Path,
    out_csv: str | Path,
    *,
    key: str = "name",
    left_col: str = "path",
    right_col: str = "path",
) -> pl.DataFrame:
    """
    根据名称匹配两个 CSV 文件，并保存结果到新的 CSV 文件
    可用于从处理结果反查源文件 (假设源文件名与处理结果一致)
    """

    left = pl.read_csv(left_csv).rename({left_col: "left_path"})
    right = pl.read_csv(right_csv).rename({right_col: "right_path"})

    result = left.join(right, on=key, how="left")
    result.write_csv(out_csv)

    return result
