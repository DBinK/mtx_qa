# config.py
import os
from dataclasses import dataclass
from enum import Enum

from dotenv import load_dotenv

load_dotenv()  # 加载环境变量


# ===== 类型定义 =====
@dataclass(frozen=True, slots=True)
class ModelCfg:
    model: str
    base_url: str
    api_key: str
    system_prompt: str = ""
    timeout: float = 60.0


# ===== 环境变量 =====
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY")

# ===== 常量 =====
ALIYUN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
LMS_BASE_URL = "http://127.0.0.1:12345/v1"


# ===== 配置 =====
class ModelID(str, Enum):
    ALIYUN = "ALIYUN"
    LMS = "LMS"
    VLLM = "VLLM"

_configs: dict[ModelID, ModelCfg] = {
    ModelID.ALIYUN: ModelCfg(
        model="qwen3.5-flash",
        system_prompt=" ",
        api_key=DASHSCOPE_API_KEY, # type: ignore
        base_url=ALIYUN_BASE_URL,
    ),
    ModelID.LMS: ModelCfg(
        model="qwen3.5-35b-a3b-uncensored-hauhaucs-aggressive",
        system_prompt=" ",
        api_key="any_string",
        base_url=LMS_BASE_URL,
    ),
    ModelID.VLLM: ModelCfg(
        model="qwen3.6-35b",
        system_prompt=" ",
        api_key="sk-synapath519ext2025",
        base_url="http://127.0.0.1:18434/v1",
    ),
    # "ucloud": {
    #     "model": "Qwen/Qwen3.5-35B-A3B-FP8",
    #     "api_key": "any_string",
    #     "base_url": UCLOUD_BASE_URL,
    # },
    # "lms": {
    #     "model": "qwen3.5-35b-a3b-uncensored-hauhaucs-aggressive",
    #     # "model": "qwen/qwen3.5-35b-a3b",
    #     "api_key": "any_string",
    #     # "base_url": "http://10.60.93.217:1234/v1",
    #     "base_url": "http://127.0.0.1:1234/v1",
    # },
    # "vllm": {
    #     "model": "qwen3.5-27b",
    #     "api_key": VLLM_API_KEY,
    #     "base_url": "http://127.0.0.1:19434/v1",
    #     # "model": "qwen3.5-35b",
    #     # "api_key": VLLM_API_KEY,
    #     # "base_url": "http://127.0.0.1:18434/v1",
    # }
}
 
 
# ===== 对外暴露的工具函数 =====
def get_config(provider: ModelID | str = ModelID.LMS) -> ModelCfg:
    """统一访问入口，支持传入枚举实例或直接传入字符串名称"""
    
    # 兼容处理外部的字符串输入
    if isinstance(provider, str):
        # 自动转换为大写匹配枚举值
        provider = ModelID(provider.upper())
        
    config = _configs[provider]
    
    # 延迟校验：仅在实际需要获取阿里云配置且缺失 key 时才报错
    if provider == ModelID.ALIYUN and not config.api_key:
        raise ValueError("请设置 DASHSCOPE_API_KEY 环境变量")
        
    return config