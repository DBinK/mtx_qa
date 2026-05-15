import polars as pl
from rich import print as rprint

from mtx_qa.custom.robotera.structs import ClipInfo

df = pl.read_csv("tmp/paths/0511_s.csv")

labels = [
    
    # 地面物品整理
    "垃圾入篓",
    "玩具收纳入筐",
    
    # 家庭厨房
    "厨房切菜",
    
    # 餐具收纳
    "杯子收纳入筒",
    "盘子堆叠归置",

    # 拼装桌面物品
    "积木入盒",
    # "积木码放",
    
    # 收纳桌面物品收纳桌面物品
    "饮料瓶装盖",
    "瓶罐收纳",
    
    # 书桌桌面整理
    "书本整理归位",
    "饮料集中摆放",
    
    # 桌面清洁
    # "桌面擦拭清洁",
    "桌面喷洒清洁剂",
    
    # 立式洗衣机衣物投放
    # "洗衣机关盖",
    # "洗衣机开盖",
    "洗衣液添加入槽",
    "衣物放入洗衣桶",
    
    # 衣物折叠归置
    "毛巾折叠归置",
    "外套折叠归置",
    # "袜子折叠归置",
    
    # 被褥整理
    "棉被折叠归置",
]

n = 2  # 每类取 n 个

result = (
    df.filter(pl.col("subtask_label").is_in(labels))
    .with_columns(pl.col("subtask_label").cast(pl.Utf8))
    .sort("subtask_label")
    .group_by("subtask_label")
    .head(n)
)

result.write_csv("tmp/paths/0511_sample.csv")

# 同时打印 path 和 subtask_label
clip_list = []
for row in result.iter_rows(named=True):
    rprint(f"Path: {row['path']}, Subtask Label: {row['subtask_label']}")
    clip = ClipInfo.from_dict(row)
    clip_list.append(clip)

