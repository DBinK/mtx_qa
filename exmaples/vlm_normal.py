from datetime import datetime
from pathlib import Path

from rich import print as rprint
from rich.progress import track

from mtx_qa.batch.b64 import cv2_list_to_base64
from mtx_qa.batch.prompt import build_messages
from mtx_qa.batch.scan import find_clips
from mtx_qa.media.sample import extract_frames
from mtx_qa.utils.recorder import CsvWriter, Recorder
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import llm_config

vid_root = Path("data/housework/")

clips_list = find_clips(vid_root).unwrap_or([])

rprint(clips_list)

bot = ChatBot(llm_config.get("lms", {}), silent=True)

suffix = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_path = Path(f"data/vlm/vlm_ret.{suffix}.csv")

csv_writer = CsvWriter(fieldnames=["clip_info", "src", "en", "zh", "timestamp"])

rec = Recorder(csv_path, writer=csv_writer, auto_timestamp=True)

for clip in track(clips_list):
    frame_list = extract_frames(clip.path, max_width=480, num_frames=3)
    b64_list = cv2_list_to_base64(frame_list)

    messages = build_messages(clip.info, b64_list)

    desc_en = bot.chat_with_messages(messages, True)
    desc_zh = bot.chat(f"把下面desc字段内容翻译成中文, 依旧返回json: {desc_en}", json_mode=True)
    print(desc_en, "\n",desc_zh, "\n\n")

    rec.record({"clip_info": clip.info, "src": clip.file_name, "en": desc_en, "zh": desc_zh})
    
rec.close()
