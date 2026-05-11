import os
import shutil
import time
from pathlib import Path
from typing import Callable, Iterable

from rich.progress import track
from send2trash import send2trash

from mtx_qa.utils.log import logger

# 类型定义
FilterFunc = Callable[[Path], bool]


def find_files(
    root: str | Path,
    suffixes: Iterable[str] | None = None,
    include: Iterable[str] | None = None,
    recursive: bool = True,
    filter_fn: FilterFunc | None = None,
    verbose: bool = True,
) -> list[Path]:
    """
    在指定目录下查找文件, 支持扩展名、文件名包含关键字、自定义过滤器

    Arguments:
        root: 根目录路径
        suffixes: 扩展名元组, 例如 (".png", ".jpg")
        include: 文件名包含的关键字元组, 例如 ("train", "val")
        recursive: 是否递归搜索子目录
        filter_fn: 自定义过滤函数, 参数为 Path, 返回 bool

    Returns:
        找到的文件路径 list[Path]
    """
    root_path = Path(root)

    if suffixes is not None:
        suffixes = {s.lower() for s in suffixes}
    include_keywords = None
    if include is not None:
        include_keywords = list(include)

    paths = list(root_path.rglob("*")) if recursive else list(root_path.glob("*"))

    files_list: list[Path] = []

    # 使用 track 包装迭代器，控制是否显示进度条
    track_iter = (
        track(paths, description="查找文件...")
        if verbose
        else paths
    )

    for path in track_iter:
        if not path.is_file():
            continue

        if suffixes is not None and path.suffix.lower() not in suffixes:
            continue

        if include_keywords is not None and not all(
            keyword in path.name for keyword in include_keywords
        ):
            continue

        if filter_fn is not None and not filter_fn(path):
            continue

        files_list.append(path)

    if len(files_list) == 0:
        # raise FileNotFoundError(f"No files found in {root}")
        return []  # 返回空列表

    return files_list

def find_files_parallel(
    root: str | Path,
    suffixes: Iterable[str] | None = None,
    include: Iterable[str] | None = None,
    recursive: bool = True,
    filter_fn: FilterFunc | None = None,
    # verbose: bool = True,
) -> list[Path]:
    
    from mtx_qa.utils.parallel import parallel_map
    
    root_path = Path(root)
    
    # 统一预处理参数
    suffix_set = {s.lower() for s in suffixes} if suffixes else None
    include_list = list(include) if include else None

    # 第一步：获取所有文件路径
    logger.info(f"开始获取 {root_path.name} 下所有文件路径, 可能耗时较长, 请稍候...")
    if recursive:
        all_paths = list(root_path.rglob("*"))
    else:
        all_paths = list(root_path.glob("*"))

    # 第二步：并行过滤
    def _filter(path: Path) -> Path | None:
        if suffix_set is not None and path.suffix.lower() not in suffix_set:
            return None
        if include_list is not None and not all(kw in path.name for kw in include_list):
            return None
        if filter_fn is not None and not filter_fn(path):
            return None
        return path

    logger.info(f"{root_path.name} 下总共有 {len(all_paths)} 个文件, 开始筛选")
    results = parallel_map(_filter, all_paths, show_progress=True)
    files_list = [p for p in results if p is not None]
    
    logger.success(f"{root_path.name} 筛选后共有 {len(files_list)} 个文件")
    return files_list


def find_subdirs(
    root: str | Path,
    depth: int = 1,
    include: Iterable[str] | None = None,
    exclude: Iterable[str] | None = None,
) -> list[Path]:
    """
    查找子目录, 支持限制层数和按名称过滤

    Arguments:
        root: 根目录路径
        depth: 最大递归层数, depth >= 1
        include: 包含的目录名称列表, 例如 ["train", "val"]
        exclude: 排除的目录名称列表, 例如 ["test", "debug"]
    返回:
        满足条件的 Path 列表 list[Path]
    """
    root_path = Path(root)
    dirs_list: list[Path] = []

    # 转换过滤列表，便于处理
    include_keywords = None
    exclude_keywords = None
    if include is not None:
        include_keywords = list(include)

    if exclude is not None:
        exclude_keywords = list(exclude)

    paths = list(root_path.rglob("*"))

    for path in track(paths, description="查找子目录..."):
        if path.is_dir():
            level = len(path.relative_to(root_path).parts)

            # 层级限制
            if not (1 <= level <= depth):
                continue

            # 排除目录
            if exclude_keywords is not None:
                # 只需要看自身名字是否命中排除
                if any(
                    exclude_keyword in path.name for exclude_keyword in exclude_keywords
                ):
                    continue

            # 名称包含过滤
            if include_keywords is not None:
                if not all(
                    include_keyword in path.name for include_keyword in include_keywords
                ):
                    continue

            dirs_list.append(path)

    return dirs_list


def _apply_file_op(
    file_paths: Iterable[str | Path],
    output_dir: str | Path,
    op_func: Callable[[Path, Path], object],
    op_name: str,
    overwrite: bool = False,
    verbose: bool = False,
) -> dict:
    """
    通用文件操作逻辑（保持原有逻辑框架，微调目录覆盖处理）
    """
    start_time = time.time()
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    success_files = []
    failed_files = []
    file_paths_list = list(file_paths)

    # 使用 track 包装迭代器，控制是否显示进度条
    track_iter = (
        track(file_paths_list, description=f"{op_name}...")
        if verbose
        else file_paths_list
    )

    for file_path in track_iter:
        try:
            src = Path(file_path)
            dst = output_path / src.name

            # 禁止对同一路径操作
            if src.resolve() == dst.resolve():
                raise RuntimeError(f"禁止对同一路径执行文件操作: {src}")

            # 检查源是否存在
            if not src.exists():
                if verbose:
                    print(f"源不存在: {src}")
                continue

            # 处理目标已存在的情况
            if dst.exists():
                if not overwrite:
                    if verbose:
                        print(f"跳过已存在: {dst}")
                    continue
                else:
                    # 如果强制覆盖且目标是文件/链接，先删除，防止报错
                    # 注意：如果目标是目录且操作是copytree，通常不需要删除(dirs_exist_ok=True)
                    # 但为了通用性，若是文件则删除，若是目录视具体操作函数而定
                    if dst.is_file() or dst.is_symlink():
                        dst.unlink()
                    # 如果 dst 是目录，交给 op_func 内部处理或由 shutil 覆盖

            if verbose:
                print(f"{op_name}: {src} → {dst}")

            op_func(src, dst)
            success_files.append(str(dst))

        except Exception as e:
            failed_files.append({"path": str(file_path), "error": str(e)})
            if verbose:
                print(f"失败 {file_path}: {e}")

    return {
        "success": len(failed_files) == 0,
        "elapsed": time.time() - start_time,
        "total": len(file_paths_list),
        "success_count": len(success_files),
        "fail_count": len(failed_files),
        "output_dir": str(output_path),
        "success_files": success_files,
        "failed_files": failed_files,
    }


# --- 核心修改部分 ---


def _smart_copy(src: Path, dst: Path):
    """智能复制：区分文件和目录"""
    if src.is_dir():
        # dirs_exist_ok=True 允许合并/覆盖目录 (Python 3.8+)
        shutil.copytree(src, dst, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def _smart_hardlink(src: Path, dst: Path):
    """
    智能硬链接：拦截目录，跨设备自动降级为复制
    """
    if src.is_dir():
        raise IsADirectoryError(f"无法对目录创建硬链接: {src}")

    try:
        os.link(src, dst)  # 尝试创建硬链接

    except OSError as e:
        # Errno 18 是跨设备链接错误 (Invalid cross-device link)
        # Windows 上有时也会报类似的 OSError
        logger.exception(f"降级为复制, 创建硬链接失败: {src} -> {dst}, 原因: {e}")
        _smart_copy(src, dst)  # 降级为复制


def _smart_softlink(src: Path, dst: Path):
    """创建软链接（符号链接）"""
    # os.symlink(src, dst)
    if src.is_dir():
        raise IsADirectoryError(f"无法对目录创建软链接: {src}")
    os.symlink(src.resolve(), dst)  # 用绝对路径，避免断链


def _smart_move(src: Path, dst: Path):
    """智能移动：处理目录已存在的情况"""
    # shutil.move 如果目标目录存在，会将源放到目标目录内部，而不是覆盖
    # 所以如果需要覆盖效果，且 dst 是目录，可能需要先移除 dst
    if dst.exists() and dst.is_dir():
        shutil.rmtree(dst)
    shutil.move(src, dst)


# --- 封装函数 ---


def copy_files(
    file_paths: Iterable[str | Path],  # 更加清爽
    output_dir: str | Path,
    overwrite: bool = False,
    verbose: bool = False,
) -> dict:
    return _apply_file_op(
        file_paths=file_paths,
        output_dir=output_dir,
        op_func=_smart_copy,  # 替换为智能复制
        op_name="复制",
        overwrite=overwrite,
        verbose=verbose,
    )


def move_files(
    file_paths: Iterable[str | Path],
    output_dir: str | Path,
    overwrite: bool = False,
    verbose: bool = False,
) -> dict:
    return _apply_file_op(
        file_paths=file_paths,
        output_dir=output_dir,
        op_func=_smart_move,  # 替换为智能移动（可选，视shutil.move行为需求而定）
        op_name="移动",
        overwrite=overwrite,
        verbose=verbose,
    )


def link_files_hard(
    file_paths: Iterable[str | Path],
    output_dir: str | Path,
    overwrite: bool = False,
    verbose: bool = False,
) -> dict:
    return _apply_file_op(
        file_paths=file_paths,
        output_dir=output_dir,
        op_func=_smart_hardlink,  # 增加目录检查
        op_name="硬链接",
        overwrite=overwrite,
        verbose=verbose,
    )


def link_files_soft(
    file_paths: Iterable[str | Path],
    output_dir: str | Path,
    overwrite: bool = False,
    verbose: bool = False,
) -> dict:
    """
    将文件以【软链接】方式放入目标目录
    """
    return _apply_file_op(
        file_paths=file_paths,
        output_dir=output_dir,
        op_func=_smart_softlink,
        op_name="软链接",
        overwrite=overwrite,
        verbose=verbose,
    )


def link_trees(
    src_roots: Iterable[Path | str],
    dst_root: Path | str,
    overwrite: bool = False,
    verbose: bool = False,
    *,
    link_suffixes: set[str] = {".mp4"},
    ignore_dirs: set[str] | None = None,
) -> dict:
    """
    将多个源目录树复制到目标目录，对指定后缀的文件创建硬链接，其他文件正常复制。

    Arguments:
        src_roots (Iterable[Path | str]): 源根目录路径列表
        dst_root (Path | str): 目标根目录路径
        overwrite (bool): 是否覆盖已存在的目标文件，默认为 False
        verbose (bool): 是否输出详细信息，默认为 False
        link_suffixes (set[str], optional): 需要创建硬链接的文件后缀集合，默认为 {".mp4"}
        ignore_dirs (set[str] | None, optional): 需要忽略的目录名集合，默认为 None

    Returns:
        dict: 包含操作结果的字典
    """
    start_time = time.time()
    dst_root = Path(dst_root)

    # 统一转为小写比较，防止大小写敏感问题
    link_suffixes = {s.lower() for s in link_suffixes}
    ignore_dirs = set() if ignore_dirs is None else set(ignore_dirs)

    success_dirs = []
    failed_dirs = []
    src_roots_list = list(src_roots)

    for src_root in track(src_roots_list, description="链接目录树..."):
        try:
            src_root = Path(src_root)

            # 检查源是否存在
            if not src_root.exists():
                if verbose:
                    print(f"源不存在: {src_root}")
                continue

            # 禁止对同一路径操作
            if src_root.resolve() == dst_root.resolve():
                raise RuntimeError(f"禁止对同一路径执行文件操作: {src_root}")

            # 计算目标目录路径
            target_base_dir = dst_root / src_root.name

            # 处理目标目录已存在的情况
            if target_base_dir.exists():
                if not overwrite:
                    if verbose:
                        print(f"跳过已存在目录: {target_base_dir}")
                    continue
                else:
                    # 如果强制覆盖且目标是文件/链接，先删除
                    if target_base_dir.is_file() or target_base_dir.is_symlink():
                        target_base_dir.unlink()
                    # 如果是目录，我们将在下面的处理中覆盖内容

            # 遍历源目录
            for root, dirs, files in os.walk(src_root):
                root_path = Path(root)

                # --- 关键优化：原地修改 dirs 列表，阻止 os.walk 进入被忽略的目录 ---
                # 注意：必须修改 dirs 列表的内容，不能重新赋值
                dirs[:] = [d for d in dirs if d not in ignore_dirs]

                # 计算当前相对路径
                rel_path = root_path.relative_to(src_root)
                target_dir = target_base_dir / rel_path

                # 确保目标目录存在
                if not target_dir.exists():
                    target_dir.mkdir(parents=True, exist_ok=True)

                for file in files:
                    src_file = root_path / file
                    dst_file = target_dir / file

                    # 检查目标文件是否已存在
                    if dst_file.exists():
                        if overwrite:  # 如果设置了覆盖，先删除已存在的文件
                            dst_file.unlink()
                        else:  # 如果不覆盖，跳过此文件
                            continue

                    if verbose:
                        print(f"链接: {src_file} → {dst_file}")

                    if src_file.suffix.lower() in link_suffixes:
                        _smart_hardlink(src_file, dst_file)
                    else:
                        _smart_copy(src_file, dst_file)

            success_dirs.append(str(target_base_dir))

        except Exception as e:
            failed_dirs.append({"path": str(src_root), "error": str(e)})
            if verbose:
                print(f"失败 {src_root}: {e}")

    return {
        "success": len(failed_dirs) == 0,
        "elapsed": time.time() - start_time,
        "total": len(src_roots_list),
        "success_count": len(success_dirs),
        "fail_count": len(failed_dirs),
        "output_dir": str(dst_root),
        "success_dirs": success_dirs,
        "failed_dirs": failed_dirs,
    }


def _apply_named_dir_op(
    file_paths: Iterable[str | Path],
    output_dir: str | Path,
    op_func: Callable[[Path, Path], object],
    op_name: str,
    overwrite: bool = False,
    verbose: bool = False,
) -> dict:
    start_time = time.time()

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    success_files = []
    failed_files = []

    file_paths_list = list(file_paths)

    track_iter = (
        track(file_paths_list, description=f"{op_name}到命名目录...")
        if verbose
        else file_paths_list
    )

    for file_path in track_iter:
        try:
            src = Path(file_path)

            if not src.is_file():
                raise IsADirectoryError(f"只支持文件: {src}")

            subdir = output_path / src.stem
            subdir.mkdir(parents=True, exist_ok=True)

            dst = subdir / src.name

            if src.resolve() == dst.resolve():
                raise RuntimeError(f"禁止对同一路径执行文件操作: {src}")

            if dst.exists():
                if not overwrite:
                    if verbose:
                        logger.info(f"跳过已存在: {dst}")
                    continue
                dst.unlink()

            if verbose:
                logger.info(f"{op_name}: {src} → {dst}")

            op_func(src, dst)
            success_files.append(str(dst))

        except Exception as e:
            failed_files.append({"path": str(file_path), "error": str(e)})
            if verbose:
                logger.error(f"{op_name}失败 {file_path}: {e}")

    return {
        "success": len(failed_files) == 0,
        "elapsed": time.time() - start_time,
        "total": len(file_paths_list),
        "success_count": len(success_files),
        "fail_count": len(failed_files),
        "output_dir": output_path.as_posix(),
        "success_files": success_files,
        "failed_files": failed_files,
    }


def copy_files_to_named_dirs(
    file_paths: Iterable[str | Path],
    output_dir: str | Path,
    overwrite: bool = False,
    verbose: bool = False,
) -> dict:
    return _apply_named_dir_op(
        file_paths=file_paths,
        output_dir=output_dir,
        op_func=_smart_copy,
        op_name="复制",
        overwrite=overwrite,
        verbose=verbose,
    )


def link_files_to_named_dirs(
    file_paths: Iterable[str | Path],
    output_dir: str | Path,
    overwrite: bool = False,
    verbose: bool = False,
) -> dict:
    return _apply_named_dir_op(
        file_paths=file_paths,
        output_dir=output_dir,
        op_func=_smart_hardlink,
        op_name="硬链接",
        overwrite=overwrite,
        verbose=verbose,
    )


def add_tag_to_filename(path: str | Path, tag: str) -> Path:
    """在文件名后添加标签后缀, 例如 "video.mp4" + "_stab" -> "video_stab.mp4" """
    p = Path(path)
    new_path = p.with_name(f"{p.stem}{tag}{p.suffix}")
    return new_path


def str_list(paths: list[Path]) -> list[str]:
    return [str(path) for path in paths]


def Path_list(paths: list[str]) -> list[Path]:
    return [Path(path) for path in paths]


def clear_and_create_dir(dir_path: Path):
    """重置目录，如果目录已存在则先将其移动到回收站，然后创建新目录
    Args:
        dir_path (Path): 要重置的目录路径
    """
    if dir_path.exists():
        logger.warning(f"{dir_path.as_posix()} 目录已存在, 将移动到回收站后继续")
        try:
            send2trash(dir_path)
        except Exception as e:
            logger.error(f"删除失败: {e}")  # 在容器等环境可能删除失败
            raise

    dir_path.mkdir(parents=True, exist_ok=True)


def send_files_to_trash(file_paths: Iterable[str | Path]):
    """将文件列表移动到回收站"""
    success_files = []
    failed_files = []

    file_paths_list = list(file_paths)

    for file_path in file_paths_list:
        try:
            if Path(file_path).exists():
                send2trash(file_path)
                success_files.append(str(file_path))
            else:  # 文件不存在也算作成功，因为目标状态已达成
                success_files.append(str(file_path))

        except Exception as e:
            failed_files.append(str(file_path))
            logger.warning(f"移动文件到回收站失败 {file_path}: {e}")

    return {
        "success": len(failed_files) == 0,
        "total": len(file_paths_list),
        "success_count": len(success_files),
        "fail_count": len(failed_files),
        "success_files": success_files,
        "failed_files": failed_files,
    }

def make_mirror_path(
    src_file: str | Path,
    src_root: str | Path,
    dst_root: str | Path,
    mkdir_parents: bool = False,
) -> Path:
    """
    根据 src_root 和 dst_root 拼接路径，保持目录结构一致。
    输入可以是 str 或 Path，返回 Path。
    如果 mkdir_parents=True，则自动创建父目录（类似 mkdir -p）。



    参数:
      src_file: 源文件路径
      src_root: 源根目录
      dst_root: 目标根目录
      mkdir_parents: 是否自动创建父目录

    返回:
      目标路径 Path (未创建文件，只可能创建目录)
    """
    src_file_path = Path(src_file)
    src_root_path = Path(src_root)
    dst_root_path = Path(dst_root)

    # 计算相对路径
    relative = src_file_path.relative_to(src_root_path)

    # 生成目标路径
    target_path = dst_root_path / relative

    # 自动创建父目录（只有当 mkdir_parents=True 时）
    if mkdir_parents:
        target_path.parent.mkdir(parents=True, exist_ok=True)  # parents=True 自动创建父目录，exist_ok=True 不报错即使存在

    return target_path


if __name__ == "__main__":
    from rich import print

    src_file = Path('datasets/yubobang/b7_260420/daodi_7/bilibili_BV115oYB3Ewy_1080x1920_2221s_seg_2_20s.mp4')
    src_root = Path('datasets/yubobang/b7_260420/')
    dst_root = Path('/data/source/yubobang/b7_260420/')

    print(make_mirror_path(src_file, src_root, dst_root))

    # # 示例1: 查找当前 src 目录下的所有Python文件
    # print("当前目录下的所有Python文件:")
    # python_files = find_files("src/", suffixes=[".py"])
    # print(python_files)

    # # 示例2: 查找 src 包含"util"关键字的文件
    # print("\n当前目录下文件名包含'util'的文件:")
    # util_files = find_files("src/", include=["util"])
    # print(util_files)

    # # 示例3: 查找一级子目录
    # print("\n当前目录的一级子目录:")
    # subdirs = find_subdirs(".", depth=10)
    # print(subdirs)

    # # 示例4: 使用自定义过滤器查找较大的文件(大于1KB)
    # print("\n当前目录中大于10MB的文件:")
    # large_files = find_files(
    #     ".", filter_fn=lambda p: p.is_file() and p.stat().st_size > 1024 * 1024 * 10
    # )

    # print(large_files)

    # for file in large_files:
    #     size = file.stat().st_size
    #     print(f"  {file} ({size} bytes)")
