
from mtx_qa.s3.client import create_minio_client
from mtx_qa.s3.match import dump_s3_list, match_paths_by_name

# 从 motionx 反查源视频

if __name__ == "__main__":

    mtx_csv = "tmp/mtx.csv"
    vid_csv = "tmp/vid.csv"
    match_csv = "tmp/match.csv"
    
    client = create_minio_client()

    # 获取 motionx 结果文件列表
    mtx_paths = dump_s3_list(
        client=client,
        bucket="synadata-output-wlcb",
        prefix="output/shenbipai/batch1/zitai/zitai_n10000_idx000/motionx/",
        out_csv=mtx_csv,
        recursive=True
    )

    # 获取视频文件列表
    vid_paths = dump_s3_list(
        client=client,
        bucket="synadata-source-wlcb",
        prefix="datasets/shenbipai/batch1/姿态转换/",
        out_csv=vid_csv,
        recursive=True
    )

    # 从 motionx 结果匹配 视频文件
    match_df = match_paths_by_name(mtx_csv, vid_csv, match_csv)

