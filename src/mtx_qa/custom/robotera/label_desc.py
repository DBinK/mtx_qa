
from mtx_qa.custom.robotera.prompt_desc import build_messages
from mtx_qa.custom.robotera.structs import ClipDesc
from mtx_qa.vlm.b64 import cv2_list_to_base64
import json_repair
from rich import print as rprint

from mtx_qa.custom.robotera.prepare_tasks import find_clip_info_from_clip_path
from mtx_qa.media.sample import extract_frames
from mtx_qa.vlm.chatbot import ChatBot
from mtx_qa.vlm.config import get_config, ModelID

def label_video_desc(vid_path: str, model_id: ModelID, max_width=640, num_frames=5, translate=False):
    """
    对视频进行动作标注
    
    Args:
        vid_path: 视频文件路径
        model_id: 模型ID
        max_width: 视频最大宽度
        num_frames: 每个视频帧数
        translate: 是否翻译为中文
    
    Returns:
        dict: VLM返回的动作描述结果，如果失败则返回None
    """
    # bot = ChatBot(get_config(model_id), False)
    bot = ChatBot(get_config(model_id), True)
    
    # 获取视频信息
    ret_clip_info = find_clip_info_from_clip_path(vid_path)
    if ret_clip_info.is_err():
        rprint(f"❌ 从路径 {vid_path} 提取 ClipInfo 失败: {ret_clip_info.unwrap_err()}")
        return None
    clip_info = ret_clip_info.unwrap()
    
    
    # 数据准备 (采样与编码)
    frames = extract_frames(vid_path, max_width=max_width, num_frames=num_frames)
    if not frames:
        rprint(f"❌ 从路径 {vid_path} 提取视频帧失败")
        return None
        
    img_b64_list = cv2_list_to_base64(frames)
    msgs = build_messages(clip_info.info, img_b64_list)
    
    # 构建消息并发送请求到 VLM
    res = bot.chat_with_messages(msgs, True).try_and_then(json_repair.loads)

    # 解析 VLM 响应
    if res.is_ok():
        parsed_data = res.unwrap()
        resp_dict = {"video_path": vid_path}
        
        # 确保parsed_data是字典类型
        if isinstance(parsed_data, dict):
            resp = ClipDesc.from_dict(parsed_data)
            resp_dict = resp.to_dict()
        else:
            rprint(f"❌ 解析 VLM 响应失败: {parsed_data}")
            return None
            
        if translate:
            desc_zh = (
            bot.chat(f"把下面内容翻译成中文: {resp.desc}", json_mode=False)
            .unwrap_or("翻译失败")
            )
            resp_dict.update({"desc_zh": desc_zh})
            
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

    # 读取视频列表
    video_list = [
        "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/餐饮接待类/33612/118581_202904_231602.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/17343/115105_60412_78232.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/26260/72760_2432_37904.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/26263/72820_2229_35645.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0417-0426/part_001/work-122/clips/家庭服务类/27130/62096_3714_12295.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0427/part_001/work-122/clips/餐饮接待类/34529/131651_270311_303969.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0427/part_002/work-122/clips/餐饮接待类/33659/121335_12555_43495.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0427/part_003/work-122/clips/餐饮接待类/33553/124888_23969_31359.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_001/work-122/clips/仓配物流类/38076/151415_12587_24710.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_001/work-122/clips/餐饮接待类/41980/155608_37785_47045.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_002/work-122/clips/仓配物流类/35340/145120_147347_175818.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_002/work-122/clips/仓配物流类/35342/145506_38227_65657.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_002/work-122/clips/家庭服务类/40630/140967_162676_174950.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0428/part_003/work-122/clips/餐饮接待类/41980/155609_47269_67506.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_001/work-122/clips/定制操作类/42120/157846_286806_311013.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_001/work-122/clips/定制操作类/42120/157846_286806_311013.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_001/work-122/clips/家庭服务类/19440/158994_94922_107118.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_004/work-122/clips/家庭服务类/19440/158995_108242_121722.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0429/part_004/work-122/clips/家庭服务类/19443/158913_83487_100956.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0430/part_003/work-122/clips/仓配物流类/36090/210525_236602_246152.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0430/part_003/work-122/clips/家庭服务类/32728/179066_169600_182798.mp4", 
        # "/home/ubuntu/Synadata_dev/jeff/Synadata/dyn-hamr/ego_hand_videos/202604/0430/part_004/work-122/clips/生产制造类/41656/190210_237452_253594.mp4", 
    ]

    # from mtx_qa.utils.files import copy_files
    # copy_files(video_list, "tmp/vids")
    
    # model_id = ModelID.ALIYUN
    # model_id = ModelID.GO
    # model_id = ModelID.VLLM
    model_id = ModelID.V5090

    rets_json = "tmp/ret.json"
    ret_list = []
    for vid_path in video_list:
        # label_video_action(vid_path, 2.0, 3, True)
        # ret_dict = label_video_desc(vid_path, 640, 3, False)
        ret_dict = label_video_desc(vid_path, model_id, 640, 5, True)
        if ret_dict is not None:
            ret_list.append(ret_dict)

    # # 保存结果
    # with open(rets_json, "w") as f:
    #     json.dump(ret_list, f, indent=4)
    #     rprint(f"保存结果到: {rets_json}")
    
    rprint(ret_list)