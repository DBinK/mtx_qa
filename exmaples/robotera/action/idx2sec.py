
import json
from rich import print as rprint

def index_to_sec(index: int, sec_per_action: int, frames_per_action: int):
    return index * sec_per_action / frames_per_action


def trans_action_dict(action_dict: dict, sec_per_action: int, frames_per_action: int):
    return {
        f"{index_to_sec(idx, sec_per_action, frames_per_action):.2f}": v 
        for idx, v in enumerate(action_dict.values())
    }

    
# actions = { 
#     "0": "place the cap on the table", 
#     "1": "screw the cap onto the bottle", 
#     "2": "tighten the cap", 
#     "3": "place the cap on the table", 
#     "4": "place the cap on the bottle", 
#     "5": "screw the cap onto the bottle", 
#     "6": "tighten the cap", 
#     "7": "adjust the position of the bottles", 
#     "8": "move the bottles closer" 
# }

sec_per_action = 1
frames_per_action = 2

label_json = "tmp/action/n78_nodesc.json"
trans_json = "tmp/action/n78_nodesc.json"

with open(label_json, "r") as f:
    label_list = json.load(f)

for label_dict in label_list:
    actions_with_time = trans_action_dict(label_dict["actions"], sec_per_action, frames_per_action)
    rprint(actions_with_time)
    # breakpoint()
    label_dict["actions"] = actions_with_time

with open(trans_json, "w") as f:
    json.dump(label_list, f, indent=4, ensure_ascii=False)
    rprint(f"保存结果到: {trans_json}")
