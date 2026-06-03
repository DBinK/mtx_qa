from datetime import datetime

from mtx_qa.db.schema import BatchTask, TaskStatus
from mtx_qa.utils.log import logger

from rich import print as rprint

class TaskStateMachine:
    """任务状态机"""
    st = TaskStatus

    # 状态集合
    WAITING = {st.PENDING, st.RETRY}
    WORKING = {st.PROCESSING}
    DONE = {st.SUCCESS, st.FAILED, st.CANCELED}

    # 合法转移映射
    TRANS: dict[TaskStatus, set[TaskStatus]] = {
        st.PENDING: {st.PROCESSING, st.CANCELED, st.FAILED},             
        st.RETRY: {st.PROCESSING, st.CANCELED},               
        st.PROCESSING: {st.SUCCESS, st.FAILED, st.CANCELED, st.RETRY},  # 正常处理会进入的状态
        st.FAILED: {st.RETRY, st.CANCELED},        # 允许失败重试或者放弃
        st.CANCELED: {st.PENDING, st.PROCESSING},  # 从取消恢复
        st.SUCCESS: {st.PENDING, st.PROCESSING},   # 继续处理下一阶段
    }
    @classmethod
    def trans(cls, task: BatchTask, new_status: TaskStatus) -> None:
        """
        执行状态转换。
        """
        if not cls.can_trans(task.status, new_status):
            raise ValueError(f"非法状态: {task.status} -> {new_status}")
        
        if new_status == cls.st.RETRY:
            if task.retries >= task.max_retries:
                new_status = cls.st.FAILED
                logger.warning(f"重试次数已达上限 ({task.retries} >= {task.max_retries})，无法进入重试状态")
            else: 
                task.retries += 1

        now = datetime.now()
        task.status = new_status
        task.stage_status[task.stage.value] = task.status.value
        task.updated_at = now

        # 记录开始时间：进入工作状态且尚未记录开始时
        if new_status == cls.st.PROCESSING and task.started_at is None:
            task.started_at = now

        # 记录结束时间：进入终态
        if cls.is_done(new_status):
            task.ended_at = now


    @classmethod
    def unsafe_trans(cls, task: BatchTask, new_status: TaskStatus) -> None:
        """不安全的状态转换，用于任务恢复等特殊场景"""
        # 允许从任何状态转换到新状态，但需要确保目标状态是有效的
        if new_status not in (cls.WAITING | cls.WORKING | cls.DONE):
            raise ValueError(f"无效的目标状态: {new_status}")
                
        if new_status == cls.st.RETRY:
            if task.retries >= task.max_retries:
                new_status = cls.st.FAILED
                logger.warning(f"重试次数已达上限 ({task.retries} >= {task.max_retries})，无法进入重试状态")
            else: 
                task.retries += 1

        now = datetime.now()
        old_status = task.status
        task.status = new_status
        task.stage_status[task.stage.value] = task.status.value
        task.updated_at = now

        # 如果从终态恢复到工作状态，清除结束时间
        if cls.is_done(old_status) and not cls.is_done(new_status):
            task.ended_at = None
        
        # 记录开始时间：进入工作状态且尚未记录开始时
        if new_status == cls.st.PROCESSING and task.started_at is None:
            task.started_at = now

        # 记录结束时间：进入终态
        if cls.is_done(new_status):
            task.ended_at = now


    @classmethod
    def is_waiting(cls, status: TaskStatus) -> bool:
        return status in cls.WAITING

    @classmethod
    def is_working(cls, status: TaskStatus) -> bool:
        return status in cls.WORKING

    @classmethod
    def is_done(cls, status: TaskStatus) -> bool:
        return status in cls.DONE

    @classmethod
    def can_trans(cls, cur: TaskStatus, nxt: TaskStatus) -> bool:
        return nxt in cls.TRANS.get(cur, set())
