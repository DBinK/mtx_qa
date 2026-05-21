from pathlib import Path
import json

from rich import print as rprint

from mtx_qa.custom.robotera.action.subtitle import action_to_sub

json_path = "tmp/action/n78_bottle.json"
vtt_dir = "tmp/action/videos"

vtt_dir = Path(vtt_dir)
vtt_dir.mkdir(parents=True, exist_ok=True)

with open(json_path, 'r', encoding='utf-8') as f:
    data: list[dict] = json.load(f)

    for item in data:
        # rprint(item)
        vid_name: Path = Path(item.get("name", ""))
        actions: list[dict] = item.get("actions", [])
        
        action_to_sub(actions, save_path=vtt_dir / f"{vid_name.stem}.vtt")

