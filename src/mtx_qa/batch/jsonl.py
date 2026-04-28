import json
from pathlib import Path
from rich import print as rprint

from mtx_qa.batch.scan import find_clips
from mtx_qa.batch.prompt import build_messages

from mtx_qa.batch.b64 import cv2_list_to_base64

from mtx_qa.media.sample import extract_frames

from rich.progress import track


jsonl_path = Path("data/housework/vlm.jsonl")
if jsonl_path.exists():
    text = input("已存在 jsonl 文件，是否覆盖？(y/n)")
    if text.lower() != "y":
        exit()
    else:
        jsonl_path.unlink()
else:
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)

vid_root = Path("data/housework/")

clips_list = find_clips(vid_root).unwrap_or([])

rprint(clips_list)


for clip in track(clips_list):
    frame_list = extract_frames(clip.path, max_width=480, num_frames=3)
    b64_list = cv2_list_to_base64(frame_list)

    messages = build_messages(b64_list)

    # rprint(messages)
    # breakpoint()

    jsonl_dict = {
        "custom_id": clip.file_name,
        "method": "POST",
        "url": "/v1/chat/completions",
        "body": {
            "model": "qwen3.5-flash",
            "messages": messages,
            "extra_body": {"enable_thinking": False},
        },
    }
    jsonl_str = json.dumps(jsonl_dict)
    
    with open(jsonl_path, "a", encoding="utf-8") as f:
        f.write(jsonl_str + "\n")






