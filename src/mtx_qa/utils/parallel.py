# parallel.py

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from multiprocessing import cpu_count
from typing import Any, Callable, Iterable, TypeVar

from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeRemainingColumn,
    track,
)

from mtx_qa.utils.log import logger

# ---------------------------------------------------------------------------- #
#                                  并行执行函数                                   #
# ---------------------------------------------------------------------------- #


T = TypeVar("T")  # 函数返回值类型


def _auto_submit(executor, func, item):
    """根据 item 类型智能展开参数并提交执行"""

    # dict → 作为 kwargs
    if isinstance(item, dict):
        return executor.submit(func, **item)

    # tuple / list → 作为 *args
    if isinstance(item, (tuple, list)):
        return executor.submit(func, *item)

    # 单个值 → 作为单参数调用
    return executor.submit(func, item)


def parallel_map(
    func: Callable[..., T],
    iterable: Iterable,
    num_workers: int | None = None,
    use_process: bool = False,
    show_progress: bool = False,
    per_task_timeout: float | None = None,  # 单任务最大等待时间（秒）
) -> list[T]:
    """
    并行执行函数映射操作。
    
    该函数将给定的函数应用于可迭代对象中的每个元素，支持多线程或多进程并行处理，
    并可选择显示进度条和设置单个任务的超时时间。
    
    Args:
        func (Callable[..., Any]): 要应用于每个元素的函数
        iterable (Iterable): 输入的可迭代对象, 给并行运行的函数提供参数, 可以是列表，元组，字典
        num_workers (int | None, optional): 工作线程/进程数量。如果为 None，则使用默认值
        use_process (bool, optional): 是否使用多进程而不是多线程。默认为 False（使用多线程）
        show_progress (bool, optional): 是否显示进度条。默认为 False
        per_task_timeout (float | None, optional): 单个任务的最大等待时间（秒）。如果为 None，则无超时限制
    
    Returns:
        list: 包含所有函数调用结果的列表，顺序与输入可迭代对象保持一致
        
    Examples:
        >>> def square(x):
        ...     return x * x
        >>> result = parallel_map(square, [1, 2, 3, 4], num_workers=2)
        >>> print(result)
        [1, 4, 9, 16]
    """

    # iterable 只展开一次，防止 generator 被吃掉
    items = list(iterable)
    total = len(items)

    if num_workers is None:
        num_workers = max(cpu_count() - 1, 1)

    worker_text = "多进程运行:" if use_process else "多线程运行:"
    logger.info(f"使用 {num_workers} 个 {worker_text} 运行 {func.__name__}()")

    Executor = ProcessPoolExecutor if use_process else ThreadPoolExecutor
    results = []

    executor = Executor(max_workers=num_workers)
    futures = []

    try:
        for item in items:  # 提交任务
            futures.append(_auto_submit(executor, func, item))

        if show_progress:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(bar_width=None),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                MofNCompleteColumn(),
                TimeRemainingColumn(compact=False, elapsed_when_finished=True),
            ) as progress:
                task_id = progress.add_task(
                    f"{worker_text} {func.__name__}()",
                    total=total,
                )

                try:
                    for fut in as_completed(futures):
                        try:
                            res = fut.result(timeout=per_task_timeout)
                            results.append(res)
                        except TimeoutError:
                            logger.exception("⚠️ 单任务 future 超时，已跳过")
                        except Exception as e:
                            logger.exception(f"⚠️ 单任务异常：{e}")
                        finally:
                            progress.update(task_id, advance=1)

                except KeyboardInterrupt:
                    logger.info("⚠️ 用户中断，已跳过剩余任务")
        else:
            
            try:
                for fut in as_completed(futures):
                    try:
                        res = fut.result(timeout=per_task_timeout)
                        results.append(res)
                    except TimeoutError:
                        logger.exception("⚠️ 单任务 future 超时，已跳过")
                    except Exception as e:
                        logger.exception(f"⚠️ 单任务异常：{e}")
            except KeyboardInterrupt:
                logger.info("⚠️ 用户中断，已跳过剩余任务")
    finally:
        # 关键：不等待卡死线程
        executor.shutdown(wait=False, cancel_futures=True)

    return results


def sequential_map(
    func: Callable[..., Any],
    iterable: Iterable,
    show_progress: bool = False,
) -> list:
    """
    通用串行执行 map 函数（智能自动展开参数）
    func:            要串行执行的函数
    iterable:        输入序列，可以是值、元组列表、字典列表
    show_progress:   是否显示 tqdm 进度条
    """
    results = []

    # 创建迭代器，可选择性地添加进度条
    items_iter = (
        track(
            iterable,
            total=len(list(iterable)) if show_progress else None,
            description=f"[单线程] {func.__name__}()",
            disable=not show_progress,
        )
        if show_progress
        else iterable
    )

    # 依次处理每个项目
    for item in items_iter:  # 根据 item 类型智能展开参数并执行
        if isinstance(item, dict):
            result = func(**item)
        elif isinstance(item, (tuple, list)):
            result = func(*item)
        else:
            result = func(item)

        results.append(result)

    return results


# ---------------------------------------------------------------------------- #
#                                  示例用法                                     #
# ---------------------------------------------------------------------------- #


def cpu_intensive_task(n):
    """CPU密集型任务示例 - 更复杂的计算"""
    # 执行更复杂的计算任务
    result = 0
    # 增加计算复杂度
    for i in range(n * 100000):
        result += i**0.5 * i**0.3
    return result


def io_simulated_task(n):
    """模拟IO密集型任务"""
    import time

    # 模拟网络请求或磁盘读写操作
    time.sleep(0.001)  # 模拟IO延迟
    return n * n


if __name__ == "__main__":
    import time

    logger.info("=== CPU密集型任务测试 ===")
    nums = list(range(1, 50))

    # 测试串行执行
    start_time = time.time()
    result_sequential = sequential_map(cpu_intensive_task, nums, show_progress=True)
    sequential_time = time.time() - start_time
    logger.info(
        f"串行执行结果数量：{len(result_sequential)}, 耗时: {sequential_time:.6f}秒"
    )

    # 测试线程池执行
    start_time = time.time()
    result_thread = parallel_map(
        cpu_intensive_task, nums, use_process=False, show_progress=True
    )
    thread_time = time.time() - start_time
    logger.info(f"线程池执行结果数量：{len(result_thread)}, 耗时: {thread_time:.6f}秒")

    # 测试进程池执行
    start_time = time.time()
    result_process = parallel_map(
        cpu_intensive_task, nums, use_process=True, show_progress=True
    )
    process_time = time.time() - start_time
    logger.info(
        f"进程池执行结果数量：{len(result_process)}, 耗时: {process_time:.6f}秒"
    )

    logger.info(f"线程池相对于串行的加速比: {sequential_time / thread_time:.2f}")
    logger.info(f"进程池相对于串行的加速比: {sequential_time / process_time:.2f}x")

    logger.info("\n=== IO密集型任务测试 ===")
    io_nums = list(range(1, 5000))  # IO密集型任务

    # 测试串行执行IO任务
    start_time = time.time()
    result_io_sequential = sequential_map(
        io_simulated_task, io_nums, show_progress=True
    )
    io_sequential_time = time.time() - start_time
    logger.info(
        f"串行执行IO任务结果数量：{len(result_io_sequential)}, 耗时: {io_sequential_time:.6}秒"
    )

    # 测试线程池执行
    start_time = time.time()
    result_thread = parallel_map(
        io_simulated_task, io_nums, use_process=False, show_progress=True
    )
    thread_time = time.time() - start_time
    logger.info(f"线程池执行结果数量：{len(result_thread)}, 耗时: {thread_time:.6f}秒")

    # 测试进程池执行
    start_time = time.time()
    result_process = parallel_map(
        cpu_intensive_task, nums, use_process=True, show_progress=True
    )
    process_time = time.time() - start_time
    logger.info(
        f"进程池执行结果数量：{len(result_process)}, 耗时: {process_time:.6f}秒"
    )

    logger.info(f"线程池相对于串行的加速比: {io_sequential_time / thread_time:.2f}x")
    logger.info(f"进程池相对于串行的加速比: {io_sequential_time / process_time:.2f}x")
