from datetime import datetime
from pathlib import Path

from mtx_qa.s3.client import create_minio_client
from mtx_qa.utils.parallel import parallel_map
from nonone import Result, ok, err

import polars as pl

from mtx_qa.utils.recorder import JsonlWriter, Recorder 


def download_video_files(
    bucket_name: str,
    object_name: str | Path,
    download_path: str | Path,
    recorder: Recorder | None = None
) -> Result[Path, str]:
    """
    下载文件
    """
    object_name = Path(object_name)
    download_path = Path(download_path)
    download_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        client = create_minio_client()
        client.fget_object(
            bucket_name,
            object_name.as_posix(),
            download_path.as_posix(),
        )

        if recorder is not None:
            recorder.record({
                    "status": "success",
                    "object_name": str(object_name),
                    "download_path": str(download_path),
                })
            
        # print(f"Downloaded {object_name} to {download_path}")
        return ok(download_path)

    except Exception as e:
        if recorder is not None:
            recorder.record({
                "status": "failed",
                "object_name": str(object_name),
                "download_path": str(download_path),
                "error_message": str(e),
            })

        # print(f"Failed to download {object_name} to {download_path}: {e}")
        return err(str(e))
    
def download_video_files_to_dir(
    bucket_name: str,
    object_name: str | Path,
    download_dir: str | Path,
    recorder: Recorder | None = None
) -> Result[Path, str]:
    """
    下载文件
    """
    object_name = Path(object_name)
    download_dir = Path(download_dir)
    download_dir.mkdir(parents=True, exist_ok=True)

    download_path = download_dir / object_name.name

    try:
        client = create_minio_client()
        client.fget_object(
            bucket_name,
            object_name.as_posix(),
            download_path.as_posix(),
        )

        if recorder is not None:
            recorder.record({
                    "status": "success",
                    "object_name": str(object_name),
                    "download_path": str(download_path),
                })
            
        print(f"[green]Downloaded {object_name} to {download_path}")
        return ok(download_path)

    except Exception as e:
        if recorder is not None:
            recorder.record({
                "status": "failed",
                "object_name": str(object_name),
                "download_path": str(download_path),
                "error_message": str(e),
            })
            
        print(f"[red]Failed to download {object_name} to {download_path}: {e}")
        return err(str(e))
    

if __name__ == "__main__":
    bucket = "synadata-source-wlcb"

    csv_path = "tmp/match_lite.csv"
    download_dir = "tmp/vid"

    jsonl_path = "tmp/download.jsonl"
    recorder = Recorder(jsonl_path, writer=JsonlWriter(), auto_timestamp=True)

    paths = (
        pl.read_csv(csv_path)
        .get_column("right_path")
        .drop_nulls()
        .to_list()
    )

    args = [(bucket, path, download_dir, recorder) for path in paths]

    results = parallel_map(
        func=download_video_files,
        iterable=args,
        num_workers=2,
        use_process=False,
        show_progress=True,
        per_task_timeout=1,
    )