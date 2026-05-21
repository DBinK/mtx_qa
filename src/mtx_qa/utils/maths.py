"""
数学工具函数模块
包含各种纯数学函数，如抽样、统计、数值计算等
"""

import random

from typing import TypeVar

T = TypeVar("T")


def random_sample(lst: list[T], ratio: float, seed: int | None = None) -> list[T]:
    """
    从列表中随机抽取指定比例的元素
    
    Args:
        lst: 输入列表
        ratio: 抽取比例，范围 (0, 1]
        seed: 随机种子，用于可复现性
    
    Returns:
        抽取的元素列表
    
    Raises:
        ValueError: 当 ratio 不在有效范围内时
    """
    if ratio <= 0 or ratio > 1:
        raise ValueError("ratio 应该在 (0, 1] 范围内")
    
    if not lst:
        return []
    
    if seed is not None:
        random.seed(seed)
    
    n = len(lst)
    sample_size = max(1, int(n * ratio))  # 至少抽取1个元素
    return random.sample(lst, sample_size)


def uniform_sample(lst: list[T], ratio: float) -> list[T]:
    """
    从列表中均匀抽取指定比例的元素（等间隔采样）
    
    Args:
        lst: 输入列表
        ratio: 抽取比例，范围 (0, 1]
    
    Returns:
        抽取的元素列表
    
    Raises:
        ValueError: 当 ratio 不在有效范围内时
    """
    if ratio <= 0 or ratio > 1:
        raise ValueError("ratio 应该在 (0, 1] 范围内")
    
    if not lst:
        return []
    
    step = max(1, int(1 / ratio))
    return lst[::step]