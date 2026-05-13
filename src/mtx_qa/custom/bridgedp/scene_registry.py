from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


# =========================
# 1. 枚举：场景文件夹名
# =========================
class SceneFolder(StrEnum):
    xingzhou = "xingzhou"  # 常规行走与奔跑
    fengge   = "fengge"    # 其他风格行走
    dixing   = "dixing"    # 复杂地形 / 地形适应
    zitai    = "zitai"     # 姿态转换
    yidong   = "yidong"    # 爬行 / 跳跃 / 移动
    zhuaqu   = "zhuaqu"    # 日常抓取
    banyun   = "banyun"    # 负重 / 搬运 / 推拉
    jiawu    = "jiawu"     # 常见工具 / 家务操作
    tiyu     = "tiyu"      # 体育竞技
    wushu    = "wushu"     # 武术与格斗
    wudao    = "wudao"     # 舞蹈艺术
    ganrao   = "ganrao"    # 被动干扰 / 失衡
    daodi    = "daodi"     # 倒地与保护
    huifu    = "huifu"     # 恢复起身
    zhiti    = "zhiti"     # 肢体语言
    jiechu   = "jiechu"    # 接触式社交


# =========================
# 2. 数据结构
# =========================
@dataclass(frozen=True)
class SceneMeta:
    id: int
    folder: SceneFolder  # 文件夹名
    scene: str           # 具体场景
    category: str        # 大类


# =========================
# 3. 原始数据
# =========================
SCENE_LIST: list[SceneMeta] = [
    SceneMeta(1, SceneFolder.xingzhou, "常规行走与奔跑", "基础位移与姿态转换"),
    SceneMeta(2, SceneFolder.fengge, "其他风格行走", "基础位移与姿态转换"),
    SceneMeta(3, SceneFolder.dixing, "复杂地形 地形适应", "基础位移与姿态转换"),
    SceneMeta(4, SceneFolder.zitai, "姿态转换", "基础位移与姿态转换"),
    SceneMeta(5, SceneFolder.yidong, "爬行跳跃移动", "基础位移与姿态转换"),
    SceneMeta(6, SceneFolder.zhuaqu, "日常抓取", "物体交互与环境操控"),
    SceneMeta(7, SceneFolder.banyun, "负重、搬运、推拉", "物体交互与环境操控"),
    SceneMeta(8, SceneFolder.jiawu, "常见工具与家务", "物体交互与环境操控"),
    SceneMeta(9, SceneFolder.tiyu, "体育竞技", "专业技能与高动态运动"),
    SceneMeta(10, SceneFolder.wushu, "武术与格斗", "专业技能与高动态运动"),
    SceneMeta(11, SceneFolder.wudao, "舞蹈艺术", "专业技能与高动态运动"),
    SceneMeta(12, SceneFolder.ganrao, "被动干扰与失衡", "意外、失衡与恢复"),
    SceneMeta(13, SceneFolder.daodi, "倒地与保护", "意外、失衡与恢复"),
    SceneMeta(14, SceneFolder.huifu, "恢复起身", "意外、失衡与恢复"),
    SceneMeta(15, SceneFolder.zhiti, "肢体语言", "社交与情感表达"),
    SceneMeta(16, SceneFolder.jiechu, "接触式社交", "社交与情感表达"),
]

SCENE_STR_SET = {s.folder for s in SCENE_LIST}

# =========================
# 4. 索引结构（高频查询）
# =========================
BY_ID: dict[int, SceneMeta] = {s.id: s for s in SCENE_LIST}

BY_FOLDER: dict[SceneFolder, SceneMeta] = {
    s.folder: s for s in SCENE_LIST
}

BY_BIG_CATEGORY: dict[str, list[SceneMeta]] = defaultdict(list)
for s in SCENE_LIST:
    BY_BIG_CATEGORY[s.category].append(s)


# =========================
# 5. 常用查询函数
# =========================
def get_by_id(scene_id: int) -> SceneMeta:
    return BY_ID[scene_id]


def get_by_folder(folder: SceneFolder) -> SceneMeta:
    return BY_FOLDER[folder]


def list_by_category(category: str) -> list[SceneMeta]:
    return BY_BIG_CATEGORY[category]


def filter_by_folders(
    scenes: list[SceneMeta],
    folders: list[SceneFolder],
) -> list[SceneMeta]:
    folder_set = set(folders)
    return [s for s in scenes if s.folder in folder_set]


def map_paths_to_scene(paths: list[Path]) -> dict[Path, SceneFolder]:
    result = {}

    for path in paths:
        key = path.name.split("_")[0]

        if key not in SceneFolder.__members__:
            print(f"Unknown SceneFolder: {key} | path={path}")
            continue

        result[path] = SceneFolder(key)

    return result