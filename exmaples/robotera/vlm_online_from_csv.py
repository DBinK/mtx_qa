from pathlib import Path

from rich import print as rprint

from mtx_qa.batch.label_vlm import run_vlm_batch_from_csv
from mtx_qa.vlm.config import ModelID

if __name__ == "__main__":

    # 指定输入视频目录 (包含 meta.json 文件)
    # base_dir = Path("/home/ubuntu/Synadata_dev/summer/0417-0429_data_by_task_labels/xd_40hrs_selection")
    # csv_input_path = base_dir / "flexible_garment_folding.csv"
    # csv_input_path = base_dir / "hotel_service.csv"
    # csv_input_path = base_dir / "kitchen_dining.csv"

    # csv_input_path = Path("data/unfinished/unfin_vlm_ret.20260502_180107.hotel_service.csv")
    csv_input_path = Path("data/unfinished/unfin_vlm_ret.20260503_014805.kitchen_dining.csv")

    # 指定输出 CSV 目录
    csv_output_dir = Path("data/test")  # 会创建 vlm_ret.xxxx.csv 和 vlm_src.xxxx.csv 文件

    stats_dict = run_vlm_batch_from_csv(csv_input_path, csv_output_dir, ModelID.LMS, 4)  # 原来的 4090
    # stats_dict = run_vlm_batch_from_csv(
    #     csv_input_path,
    #     csv_output_dir,
    #     model_id=ModelID.VLLM,  # 润清api
    #     num_workers=15,
    #     timeout_per_task=60,
    # )

    rprint(f"总共标注 {stats_dict['total_clips']} 个视频")
    rprint(f"视频总时长: {stats_dict['total_duration_sec']:.2f} 秒, 约 {stats_dict['total_duration_hours']:.2f} 小时")
    rprint(f"标注总耗时: {stats_dict['spent_sec']:.2f} 秒, 约 {stats_dict['spent_hours']:.2f} 小时")
    rprint(f"标注总耗时 / 视频总时长 == {stats_dict['spent_sec']:.2f} / {stats_dict['total_duration_sec']:.2f} == {stats_dict['ratio']:.3f}")
# 