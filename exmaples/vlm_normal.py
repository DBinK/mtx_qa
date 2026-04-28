import json
from pathlib import Path
from rich import print as rprint

from mtx_qa.batch.scan import find_clips
from mtx_qa.batch.prompt import build_messages

from mtx_qa.batch.b64 import cv2_list_to_base64

from mtx_qa.media.sample import extract_frames

from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import llm_config

from mtx_qa.utils.recorder import Recorder, CsvWriter

from rich.progress import track


jsonl_path = Path("data/housework/vlm.jsonl")
if jsonl_path.exists():
    desc_en = input("已存在 jsonl 文件，是否覆盖？(y/n)")
    if desc_en.lower() != "y":
        exit()
    else:
        jsonl_path.unlink()
else:
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)

vid_root = Path("data/housework/")

clips_list = find_clips(vid_root).unwrap_or([])

rprint(clips_list)

bot = ChatBot(llm_config.get("lms", {}), silent=True)

csv_path = Path("data/housework/vlm_ret.csv")
csv_writer = CsvWriter(fieldnames=["name", "vlm", "timestamp"])
rec = Recorder(csv_path, writer=csv_writer, auto_timestamp=True)

csv_path = Path("data/housework/vlm_ret.csv")
csv_writer = CsvWriter(fieldnames=["name", "en", "zh", "timestamp"])
rec = Recorder(csv_path, writer=csv_writer, auto_timestamp=True)
# rec.record({"name": "test", "vlm": "rwwrwrwe"})

for clip in track(clips_list):
    frame_list = extract_frames(clip.path, max_width=480, num_frames=3)
    b64_list = cv2_list_to_base64(frame_list)

    messages = build_messages(b64_list)

    if messages is not None:
        desc_en = bot.chat_with_messages(messages)
        desc_zh = bot.chat(f"把下面英文原封不动翻译成中文, 不用任何解释: {desc_en}")
        print(desc_en, "\n",desc_zh, "\n\n")
    
        rec.record({"name": clip.path, "en": desc_en, "zh": desc_zh})
        
rec.close()
