

import cv2
from rich import print as rprint

from mtx_qa.custom.robotera.prepare_tasks import find_clip_info_from_clip_path, from_clip_path_find_meta_path
from mtx_qa.custom.robotera.structs import ClipInfo
from mtx_qa.media.metadata import get_video_metadata
from mtx_qa.media.sample import extract_frames
from mtx_qa.vlm.b64 import cv2_list_to_base64


prompt = """
我需要做视频标注任务, 我会给你这个视频一系列分块但顺序提供的视频帧,
你需要根据每个视频帧, 描述每个分块当前的动作描述，第一个词是机器人能执行的动词，祈使句 
,用英文, 不用任何解释, 返回json格式, 下面是一些例子: 
"""

example = """
{
    "actions": {
        0: "grasp the handle of the air fryer with the left hand",
        1: "open the air fryer with the left hand",
        2: "pick up the sweet potato with the right hand",
        3: "put the sweet potato into the air fryer",
        4: "close the air fryer",
    }
}
每个分块一个描述, 从 0 自增顺序, 描述为 json 格式
"""

def chunked(data: list, size: int) -> list[list]:
    return [
        data[i:i + size]
        for i in range(0, len(data), size)
    ]

def build_imgs_content(b64_list: list[str]) -> list:
    """
    将 base64 图片列表转为 content 列表
    """
    return [
        {
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
        }
        for b64 in b64_list
    ]

def build_chunk_messages(b64_chunks: list[list]) -> list:
    """
    构建分块视频帧分析消息
    """
    return [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": f"第 {i} 块视频帧: "},
                * build_imgs_content(b64_chunk),  # 构建图片内容
            ],
        }
        for i, b64_chunk in enumerate(b64_chunks)
    ]

def build_messages(b64_chunks: list[list], clip_info: ClipInfo) -> list:
    """
    构建视频帧分析消息
    """
    if len(b64_chunks) == 0:
        raise ValueError("b64_chunks 图像列表为空")
    
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "text", "text": f"下面是一些例子: {example}"},
                {"type": "text", "text": f"视频片段的元数据和预标注信息: {clip_info.to_prompt()}"},
            ],
        },
    ]
    # rprint(messages)  # 打印调试信息
    messages.extend(build_chunk_messages(b64_chunks))
    return messages

def build_video_action_messages(vid_path: str, sec_per_action = 1/2, frames_per_action = 3, max_width: int = 640) -> list:
    """
    根据视频路径生成用于动作标注的 VLM messages。

    Args:
        vid_path (str): 视频文件路径。
        act_per_sec (float): 每秒动作数，默认为 1/2。
        frames_per_act (int): 每组帧数，默认为 3。
        max_width (int): 抽帧时的最大宽度，默认 640。

    Returns:
        list: 符合 VLM 输入格式的消息列表。
    """
    # 获取视频信息
    ret_clip_info = find_clip_info_from_clip_path(vid_path)
    if ret_clip_info.is_err():
        raise ret_clip_info.unwrap_err()
    clip_info = ret_clip_info.unwrap()

    # 抽帧
    interval_sec = sec_per_action / frames_per_action  # 抽帧间隔
    frames = extract_frames(vid_path, max_width=max_width, interval_sec=interval_sec)
    total_frames = len(frames)

    if total_frames == 0:
        raise ValueError("未能从视频中提取任何帧")

    # 分块：每 frames_per_act 帧为一组
    idx_chunks = chunked(list(range(total_frames)), frames_per_action)
    frames_chunks = [[frames[i] for i in idx_chunk] for idx_chunk in idx_chunks]
    rprint(f"最大宽度为: {max_width} 动作数量为: {len(idx_chunks)}, 抽取的帧数量为: {total_frames}")

    # 转为 base64
    b64_chunks = [cv2_list_to_base64(chunk) for chunk in frames_chunks]

    # 构建 messages
    return build_messages(b64_chunks, clip_info)


if __name__ == "__main__":

    from mtx_qa.vlm.chatbot import ChatBot
    from mtx_qa.vlm.config import get_config, ModelID
    
    # bot = ChatBot(get_config(ModelID.LMS))
    # bot = ChatBot(get_config(ModelID.VLLM))
    bot = ChatBot(get_config(ModelID.V5090))
    # bot = ChatBot(get_config(ModelID.GO))
    # bot = ChatBot(get_config(ModelID.ALIYUN))


    vid_path = "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4"

    act_per_sec = 1 / 1  # 每隔 x 秒描述一个动作 (采样间隔)
    frames_per_act = 3          # 每个动作间隔再均匀采样 y 帧 (帧组)
    
    messages = build_video_action_messages(vid_path, act_per_sec, frames_per_act)

    res = bot.chat_with_messages(messages, True)

    # 使用 Result 接口的最佳实践
    if res.is_ok():
        resp = res.unwrap()
        print("成功获取回答")
    else:
        print(f"请求发生错误: {res.unwrap_err()}")
        exit(1)

    bot.chat(f"翻译成中文 \n {resp}")

    res_json = bot.json_loads(res.unwrap())
    if res_json.is_ok():
        json_dict = res_json.unwrap()
        # rprint(json_dict)
    else:
        print(f"JSON 解析错误: {res_json.unwrap_err()}")
    