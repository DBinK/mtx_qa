
import json_repair
from rich import print as rprint

from mtx_qa.custom.robotera.prepare_tasks import find_clip_info_from_clip_path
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
    # bot = ChatBot(get_config(model_id), False)
    bot = ChatBot(get_config(model_id), True)
    
    
    # 获取视频信息
    ret_clip_info = find_clip_info_from_clip_path(vid_path)
    if ret_clip_info.is_err():
        rprint(f"❌ 从路径 {vid_path} 提取 ClipInfo 失败: {ret_clip_info.unwrap_err()}")
        return None
    clip_info = ret_clip_info.unwrap()
    
    # 构建消息并发送请求到 VLM
    messages = build_video_action_messages(vid_path, act_per_sec, frames_per_act, clip_info=clip_info)
    res = bot.chat_with_messages(messages, True).try_and_then(json_repair.loads)

    # 解析 VLM 响应
    if res.is_ok():
        parsed_data = res.unwrap()
        resp_dict = {
            "video_path": vid_path,
            "actions": [],
        }
        
        # 确保parsed_data是字典类型后再更新resp_dict
        if isinstance(parsed_data, dict):
            resp_dict.update(parsed_data)
        else:
            return None
            
        if translate:
            _ = bot.chat(f"翻译成中文 \n {resp_dict}")
        rprint(f"动作标注完成: /{vid_path.split('/')[-1]}, 动作数量为: {len(resp_dict['actions'])}")
        return resp_dict
    else:
        rprint(f"请求发生错误: /{vid_path.split('/')[-1]} {res.unwrap_err()}")
        return None
    

if __name__ == "__main__":


    # 单视频测试
    # vid_path = ""/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4", "
    
    # act_per_sec = 1 / 1  # 每隔 x 秒描述一个动作 (采样间隔)
    # frames_per_act = 3          # 每个动作间隔再均匀采样 y 帧 (帧组)
    
    # result = label_video_action(vid_path, 1.0, 3, True)

    # 多视频测试
    import json
    from mtx_qa.utils.files import copy_files

    # 读取视频列表
    video_list = [
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/餐饮接待类/33612/118581_202904_231602.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/17343/115105_60412_78232.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/26260/72760_2432_37904.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/26263/72820_2229_35645.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0427/part_001/work-122/clips/餐饮接待类/34529/131651_270311_303969.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0427/part_002/work-122/clips/餐饮接待类/33659/121335_12555_43495.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0427/part_003/work-122/clips/餐饮接待类/33553/124888_23969_31359.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_001/work-122/clips/仓配物流类/38076/151415_12587_24710.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_001/work-122/clips/餐饮接待类/41980/155608_37785_47045.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_002/work-122/clips/仓配物流类/35340/145120_147347_175818.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_002/work-122/clips/仓配物流类/35342/145506_38227_65657.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_002/work-122/clips/家庭服务类/40630/140967_162676_174950.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_003/work-122/clips/餐饮接待类/41980/155609_47269_67506.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_001/work-122/clips/定制操作类/42120/157846_286806_311013.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_001/work-122/clips/定制操作类/42120/157846_286806_311013.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_001/work-122/clips/家庭服务类/19440/158994_94922_107118.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_004/work-122/clips/家庭服务类/19440/158995_108242_121722.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_004/work-122/clips/家庭服务类/19443/158913_83487_100956.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0430/part_003/work-122/clips/仓配物流类/36090/210525_236602_246152.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0430/part_003/work-122/clips/家庭服务类/32728/179066_169600_182798.mp4", 
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0430/part_004/work-122/clips/生产制造类/41656/190210_237452_253594.mp4", 
    ]

    # copy_files(video_list, "tmp/vids")

    rets_json = "tmp/ret.json"
    ret_list = []
    for vid_path in video_list:
        # label_video_action(vid_path, 2.0, 3, True)
        ret_dict = label_video_action(vid_path, 2.0, 3, False)
        if ret_dict is not None:
            ret_list.append(ret_dict)

    # 保存结果
    with open(rets_json, "w") as f:
        json.dump(ret_list, f, indent=4)
        rprint(f"保存结果到: {rets_json}")
    
    rprint(ret_list)