
from rich import print as rprint
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import get_config, ModelID
from mtx_qa.custom.robotera.prompt_action import build_video_action_messages

def label_video_action(vid_path: str, act_per_sec: float = 1.0, frames_per_act: int = 3, translate=False):
    """
    对视频进行动作标注
    
    Args:
        vid_path: 视频文件路径
        act_per_sec: 每秒描述的动作数量（采样间隔的倒数）
        frames_per_act: 每个动作间隔采样的帧数
    
    Returns:
        dict: VLM返回的动作描述结果，如果失败则返回None
    """
    # model_id = ModelID.ALIYUN
    # model_id = ModelID.GO
    # model_id = ModelID.VLLM
    model_id = ModelID.V5090
    bot = ChatBot(get_config(model_id))
    
    messages = build_video_action_messages(vid_path, act_per_sec, frames_per_act)
    res = bot.chat_with_messages(messages, True).and_then(bot.json_loads)

    # 使用 Result 接口的最佳实践
    if res.is_ok():
        resp_dict = res.unwrap()
        if translate:
            _ = bot.chat(f"翻译成中文 \n {resp_dict}")
        rprint(f"动作标注完成: {vid_path} ")
        return resp_dict
    else:
        print(f"请求发生错误: {res.unwrap_err()}")
        return None
    

if __name__ == "__main__":


    # 单视频测试
    # vid_path = "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4"
    
    # act_per_sec = 1 / 1  # 每隔 x 秒描述一个动作 (采样间隔)
    # frames_per_act = 3          # 每个动作间隔再均匀采样 y 帧 (帧组)
    
    # result = label_video_action(vid_path, 1.0, 3, True)

    # 多视频测试
    import json5

    paths_json = "tmp/vids.jsonc"
    rets_json = "tmp/ret.json"

    # 读取视频列表
    with open(paths_json, "r") as f:
        video_list: list = json5.load(f)

    ret_list = []
    for vid_path in video_list:
        # label_video_action(vid_path, 2.0, 3, True)
        ret_dict = label_video_action(vid_path, 2.0, 3, False)
        if ret_dict is not None:
            ret_dict.update({"video_path": vid_path})
            ret_list.append(ret_dict)

    # 保存结果
    with open(rets_json, "w") as f:
        json5.dump(ret_list, f, indent=4)
        rprint(f"保存结果到: {rets_json}")
    
    rprint(ret_list)

