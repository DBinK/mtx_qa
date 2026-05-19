
import polars as pl

from mtx_qa.utils.files import copy_files, link_files_hard

paths_csv = "tmp/select/n78.csv"

# output_dir = "/mnt/syna/synadata-source-wlcb/test/n78/"
output_dir = "tmp/action/videos/"

df = pl.read_csv(paths_csv)
video_list = df["path"].to_list()

link_files_hard(video_list, output_dir, overwrite=True, verbose=True)
