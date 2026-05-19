
import polars as pl

from mtx_qa.utils.files import copy_files

paths_csv = "tmp/select/n78.csv"

output_dir = "/mnt/syna/synadata-source-wlcb/test/n78/"

df = pl.read_csv(paths_csv)
video_list = df["path"].to_list()

copy_files(video_list, output_dir, overwrite=True, verbose=True)
