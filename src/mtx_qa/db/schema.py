
from datetime import datetime
from enum import Enum
from sqlmodel import SQLModel, Field, Column
from sqlalchemy import JSON
from sqlalchemy.ext.mutable import MutableDict

class TaskStage(str, Enum):  # 阶段
    # META = "META"  # 元数据检查
    VLM  = "VLM"   # VLM 检测
    MTX  = "MTX"   # MotionX 处理

class TaskStatus(str, Enum):  # 每个阶段经历的状态
    PENDING = "PENDING"       # 待处理 (刚注册进来的, 等待运行)
    RETRY = "RETRY"           # 待重试 (遇到可恢复错误，和 PENDING 同阶段, 等待下一次运行)
    
    # PRE_PROC = "PRE_PROC"     # 预处理 (可选)
    PROCESSING = "PROCESSING" # 处理中

    SUCCESS = "SUCCESS"       # 成功 (生命周期结束)
    FAILED = "FAILED"         # 彻底失败 (重试超限或致命错误，生命周期结束)
    CANCELED = "CANCELED"     # 已取消 (外部介入终止任务, 生命周期结束)


def init_stage_status() -> dict[str, str]:
    return {stage.value: TaskStatus.PENDING.value for stage in TaskStage}


class BatchTask(SQLModel, table=True):
    __tablename__ = "batch_tasks" # type: ignore
    
    ## 基础属性, 注册后不可变
    batch_id: int = Field(index=True)         # 批次ID, 同一批次的任务具有相同的 batch_id, 便于分组查询
    batch_note: str | None = Field(default=None, index=True)       # 批次 标记, 例如处理对象名称, 批次名称等, 便于查询和调试
    pipe_ver: str = Field(default="v0.1.0")   # 本次处理算法的版本号
    priority: int = Field(default=0)          # 优先级, 值越小优先级越高, 可选实现
    task_id: int | None = Field(default=None, primary_key=True)  # 任务ID
    file_path: str = Field(default="", index=True)        # 处理对象的文件路径, 例如视频文件路径, 采样帧文件夹路径等, 便于查询和调试
    task_params: dict[str, dict] = Field(default_factory=dict, sa_column=Column(JSON))  # 运行各阶段所需参数
    
    ## Worker 状态, 运行时更新
    debug_msg: str = Field(default="")  # 调试信息, 可用于打印临时 LOG 
    stage: TaskStage = Field(index=True)  # 当前阶段, 由 worker 在处理时更新
    status: TaskStatus = Field(index=True)  # 当前阶段运行的状态
    stage_status: dict[str, str] = Field(  # 各阶段运行状态
        # default_factory=init_stage_status,
        default_factory=dict,
        sa_column=Column(MutableDict.as_mutable(JSON))
    )
        
    # 严格只存成功结果, 例如 {"META": {...}, "VLM": {...}}
    results: dict[str, dict] = Field(
        default_factory=dict,
        sa_column=Column(MutableDict.as_mutable(JSON))
    ) 

    # 严格只存报错信息, 例如 {"VLM": "ConnectTimeout...", "META": "视频文件损坏"}
    errors: dict[str, dict] = Field(
        default_factory=dict,
        sa_column=Column(MutableDict.as_mutable(JSON))
    )

    retries: int = Field(default=0)      # 状态, 当前阶段运行失败的次数
    max_retries: int = Field(default=3)  # 属性, 最大重试次数, 可选实现, 超过后状态转为 FAILED

    ## 时间审计状态, 少量可变字段, 由 worker 在处理时更新, 便于监控和调试
    updated_at: datetime = Field(default_factory=datetime.now)    # 最后一次更新时间, worker 在处理时更新, 用于监控和调试
    next_retry_at: datetime | None = Field(default=None, index=True)  # 可选, 需要指数退避重试时记录, 下一次运行时间
    registered_at: datetime = Field(default_factory=datetime.now) # 任务注册时间, 写入后不可变
    started_at: datetime | None = Field(default=None)             # 任务开始处理时间, worker 在处理时更新
    ended_at: datetime | None = Field(default=None)               # 任务完成时间, 进入 SUCCESS/FAILED/CANCELED 状态时更新
    


