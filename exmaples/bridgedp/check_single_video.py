
from rich import print as rprint

from mtx_qa.media.metadata import FilterRules, video_filter
from mtx_qa.media.sample import extract_frames
from mtx_qa.vlm.b64 import cv2_list_to_base64
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import ModelID, get_config
from mtx_qa.custom.bridgedp.prompt import build_messages
from mtx_qa.custom.bridgedp.structs import FrameCheckResult

chatbot = ChatBot(get_config(ModelID.ALIYUN), silent=True)
meta_rules = FilterRules(
    min_width=720,
    min_height=720,
    # min_width=320,
    # min_height=320,
    min_duration=4.5,
    max_duration=21.5
)

# 定义输入的视频路径 和 要生成的缩略图路径
video_path = "tmp/vid/jiawu.mp4"

ret_filter = video_filter(video_path, meta_rules)
rprint(ret_filter)
if not ret_filter.passed:
    exit(1)

# VLM 分析
img_cv2_list = extract_frames(video_path, num_frames=4)
img_b64_list = cv2_list_to_base64(img_cv2_list)
msgs = build_messages(img_b64_list)

# 发送消息
ret_chat = chatbot.chat_with_messages(msgs)
rprint(ret_chat)

# 从文本中提取 JSON 部分 (可选)
ret_json = chatbot.extract_json(ret_chat.unwrap_or(""))

# 使用 Pydantic 结构化解析 LLM 响应
check_result = FrameCheckResult.from_json(ret_json.unwrap_or(""))

rprint(check_result)