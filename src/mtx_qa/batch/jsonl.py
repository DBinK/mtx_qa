import json

from mtx_qa.batch.scan import find_clips
from mtx_qa.batch.prompt import prompt

from mtx_qa.batch.b64 import path_list_to_base64

file_name = "1057_9728_11338.mp4"

content = [
    {"type": "text", "text": prompt},
]



jsonl = {
    "custom_id": file_name,
    "method": "POST",
    "url": "/v1/chat/completions",
    "body": {
        "model": "qwen3.5-flash",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{image1_base64}"},
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{image2_base64}"},
                    },
                ],
            }
        ],
    },
}
