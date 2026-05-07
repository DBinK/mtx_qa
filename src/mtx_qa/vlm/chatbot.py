import base64
import json
import time

from rich import print
from openai import OpenAI

from nonone import Result, ok, err, catch

from mtx_qa.vlm.config import ModelCfg, ModelID, get_config

CFG = get_config(ModelID.LMS)

class ChatBot:
    def __init__(self, config: ModelCfg = CFG, silent: bool = False):
        """初始化 ChatBot 实例"""
        
        self.silent = silent
        self.model = config.model
        self.system_prompt = config.system_prompt
        self.timeout = config.timeout

        self.client = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=config.timeout,
        )
        self.conversation = [{"role": "system", "content": self.system_prompt}]

    # ===================== 工具函数 =====================
    @catch
    def encode_img_path(self, image_path: str) -> str:
        """将图像编码为 base64 字符串（使用 @catch 自动包装为 Result）"""
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    @catch
    def encode_img_cv2(self, img) -> str:
        """将 cv2 图片（numpy 数组）编码为 base64 字符串（使用 @catch 自动包装为 Result）"""
        import cv2
        _, encoded_img = cv2.imencode('.jpg', img)
        return base64.b64encode(encoded_img.tobytes()).decode('utf-8')

    def extract_json(self, response_text: str) -> Result[str, Exception]:
        """从文本中提取 JSON 内容，返回 Result"""
        try:
            json.loads(response_text)
            return ok(response_text)
        except json.JSONDecodeError:
            pass

        first, last = response_text.find("{"), response_text.rfind("}")
        if first != -1 and last != -1:
            json_str = response_text[first : last + 1]
            try:
                json.loads(json_str)
                return ok(json_str)
            except json.JSONDecodeError as e:
                return err(e)
                
        return err(ValueError("在文本中未找到有效的 JSON 格式结构"))
    
    def json_loads(self, response_text: str) -> Result[dict, Exception]:
        """ 从响应文本中提取 JSON 字符串并加载为字典 """
        json_res = self.extract_json(response_text)
        
        # 提取失败直接传递错误
        if json_res.is_err():
            if not self.silent:
                print("解析提取的JSON字符串失败")
            return err(json_res.unwrap_err())
            
        try:
            return ok(json.loads(json_res.unwrap()))
        except json.JSONDecodeError as e:
            if not self.silent:
                print("解析提取的JSON字符串失败")
            return err(e)

    # ===================== 公共辅助函数 =====================
    def _build_message_content(self, text: str, img_base64: str | None):
        """ 如果需要图片, 则构造 message 内容为 [text, image_url] """
        if img_base64:
            return [
                {"type": "text", "text": text},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}},
            ]
        return text

    def _build_messages(self, content, use_history: bool):
        """ 如果需要历史对话, 则构造消息列表 """
        if use_history:
            msgs = self.conversation.copy()
            msgs.append({"role": "user", "content": content})
        else:
            msgs = [self.conversation[0], {"role": "user", "content": content}]
        return msgs

    def _build_api_params(self, messages, json_mode: bool):
        """ 统一构造 API 调用参数 """
        params = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "stream": True,
            "extra_body": {
                "chat_template_kwargs": {  
                    "enable_thinking": False  # 控制模型是否思考
                }
            }
        }
        return params

    def _stream_response(self, response) -> Result[tuple[str, float], Exception]:
        """统一处理流式输出，超时不再 raise 而是返回 err"""
        if not self.silent:
            print(f"\n模型: {self.model} 流式输出响应: ", flush=True)
        
        parts = []
        first_token_time = None
        last_token_time = time.time()
        
        try:
            for chunk in response:
                now = time.time()
                if now - last_token_time > self.timeout:
                    return err(TimeoutError("LLM streaming 长时间无响应"))

                if not chunk.choices:
                    continue

                content = chunk.choices[0].delta.content or ""
                if first_token_time is None and content:
                    first_token_time = time.time()
                parts.append(content)
                last_token_time = time.time() # 别忘了更新 token 接收时间
                
                if not self.silent: 
                    print(content, end="", flush=True)
                    
        except Exception as e:
            return err(e)
        
        if not self.silent:
            print("\n") 

        return ok(("".join(parts), first_token_time or time.time()))

    # ===================== 核心功能函数 =====================
    def chat(self, user_input: str, img_base64: str | None = None, json_mode=False, use_history=False) -> Result[str, Exception]:
        """普通聊天接口，全面接入 Result 处理流程"""
        msg_content = self._build_message_content(user_input, img_base64)
        messages = self._build_messages(msg_content, use_history)
        params = self._build_api_params(messages, json_mode)

        try:
            response = self.client.chat.completions.create(**params)
        except Exception as e:
            return err(e)

        stream_res = self._stream_response(response)
        if stream_res.is_err():
            return err(stream_res.unwrap_err())
            
        text, _ = stream_res.unwrap()

        if use_history:
            self.conversation += [
                {"role": "user", "content": msg_content},
                {"role": "assistant", "content": text},
            ]
            
        if json_mode:
            return self.extract_json(text)

        return ok(text) 
    
    def chat_with_messages(self, messages: list[dict], json_mode: bool = False) -> Result[str, Exception]:
        params = self._build_api_params(messages, json_mode)
        
        try:
            response = self.client.chat.completions.create(**params)
        except Exception as e:
            return err(e)
            
        stream_res = self._stream_response(response)
        if stream_res.is_err():
            return err(stream_res.unwrap_err())
            
        text, _ = stream_res.unwrap()

        if json_mode:
            return self.extract_json(text)

        return ok(text)

    def clear_history(self):
        """清除对话历史"""
        self.conversation = [self.conversation[0]]


if __name__ == "__main__":
    from mtx_qa.vlm.config import get_config, ModelID

    # bot = ChatBot(get_config(ModelID.LMS))
    bot = ChatBot(get_config(ModelID.VLLM))
    # bot = ChatBot(get_config(ModelID.GO))
    # bot = ChatBot(get_config(ModelID.ALIYUN))
    
    # 使用 Result 接口的最佳实践
    res = bot.chat("你好")
    if res.is_ok():
        print(f"成功获取回答: {res.unwrap()}")
    else:
        print(f"请求发生错误: {res.unwrap_err()}")