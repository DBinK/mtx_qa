

example = """
{
    "task": "assemble_disassemble_legos",
    "desc": "Assemble five legos on a green tablecloth while sitting against a blue background."
}
{
    "task": "insert_remove_furniture_bench_cabinet",
    "desc": "Insert dice into the cabinet on a blue tablecloth with a pink background."
}
{
    "task": "dry_hands",
    "desc": "Dry hands using a yellow cloth while sitting at a wooden table with a brown background."
}
{
    "task": "insert_and_remove_airpods",
    "desc": "Insert a blacktip AirPod while sitting at a wooden table with a brown background."
}
{
    "task": "measure_objects",
    "desc": "Pick up the measuring tape and measure the dimensions of the mini piano while sitting against a white background."
}
{
    "task": "type_keyboard",
    "desc": "Use fingers of one or both hands to type on a keyboard while sitting with a blue background."
}
{
    "task": "make_sandwich",
    "desc": "Make a sandwich by placing ham, cheese, and lettuce between two pieces of toasted bread while sitting at a table with a white background."
}
{
    "task": "vertical_pick_and_place",
    "desc": "Pick up the creamer from the wooden table and place it vertically at another location on the table."
}
{
    "task": "open_close_insert_remove_tupperware",
    "desc": "Open the medium-sized tupperware and insert bread while sitting at a table with a green tablecloth and brown background."
}
{
    "task": "assemble_disassemble_furniture_bench_drawer",
    "desc": "Assemble the drawer from furniture bench while sitting at a table with a red tablecloth and lavender background."
}
{
    "task": "basic_pick_place",
    "desc": "Pick up the gray screw from the table with the right hand and place it into the yellow bowl."
}
{
    "task": "clean_surface",
    "desc": "Scrub the surface while sitting with no tablecloth."
}
{
    "task": "open_close_insert_remove_case",
    "desc": "Open the case, insert the pad and plush into it, and then close the case on the wooden table."
}
{
    "task": "stack",
    "desc": "Stack the block onto another block on a blue tablecloth with a pink background while sitting."
}
{
    "task": "dry_hands_towel",
    "desc": "Dry hands using a towel."
}
{
    "task": "insert_remove_usb",
    "desc": "Insert the white USB into a port while sitting at a table with a white background."
}
{
    "task": "open_close_insert_remove_tupperware",
    "desc": "Open the medium-sized tupperware, insert bread, and then close it while sitting at a table with a green tablecloth and brown background."
}
{
    "task": "charge_uncharge_airpods",
    "desc": "Charge the AirPods using a lightning connector while sitting at a table with a pink tablecloth and lavender background."
}
{
    "task": "assemble_disassemble_furniture_bench_square_table",
    "desc": "Assemble a square table from furniture bench while sitting at a table with a green tablecloth and white background."
}
{
    "task": "throw_and_catch_ball",
    "desc": "Throw a green ball upward from the left hand while sitting at a wooden table, then catch it with the same hand."
}
"""

prompt = """
我需要做视频标注任务, 我会给你这个视频的预标注信息和一系列顺序提供的视频帧,
你需要根据视频帧, 给视频起个短语标题 (task 字段), 仅用一句话客观描述视频内容 (desc 字段), 用英文, 不用任何解释, 返回json格式, 下面是一些例子: 
"""

def build_imgs_content(b64_list: list[str]) -> list:
    """
    将base64 图片列表转为 content 列表
    """
    return [
        {
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
        }
        for b64 in b64_list
    ]

def build_messages(clip_info: str, b64_list: list[str]) -> list:
    """
    构建视频帧分析消息
    """
    if len(b64_list) == 0:
        raise ValueError("b64_list 图像列表为空")
    
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                # {"type": "text", "text": f"预标注信息: {clip_info}"},
                {"type": "text", "text": f"下面是一些例子: {example}"},
                {"type": "text", "text": "下面是已采样的视频帧: "},
                * build_imgs_content(b64_list),  # 构建图片内容
            ],
        },
    ]
    return messages

