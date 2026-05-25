import base64
import json
from pathlib import Path
import re
import time

from rich import print as rprint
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

        _, encoded_img = cv2.imencode(".jpg", img)
        return base64.b64encode(encoded_img.tobytes()).decode("utf-8")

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
        """从响应文本中提取 JSON 字符串并加载为字典"""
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
                error_str = str(e)
                rprint(f"解析提取的JSON字符串失败: {error_str}")
            return err(e)

    # ===================== 公共辅助函数 =====================
    def _build_message_content(self, text: str, img_base64: str | None):
        """如果需要图片, 则构造 message 内容为 [text, image_url]"""
        if img_base64:
            return [
                {"type": "text", "text": text},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"},
                },
            ]
        return text

    def _build_messages(self, content, use_history: bool):
        """如果需要历史对话, 则构造消息列表"""
        if use_history:
            msgs = self.conversation.copy()
            msgs.append({"role": "user", "content": content})
        else:
            msgs = [self.conversation[0], {"role": "user", "content": content}]
        return msgs

    def _build_api_params(
        self,
        messages: list[dict],
        json_mode: bool = False,
        enable_thinking: bool = False,
        fps: float = 1,
    ) -> dict:
        """构造 vLLM OpenAI Compatible API 参数"""

        params = {
            "model": self.model,  # 模型名
            "messages": messages,  # OpenAI 标准消息格式
            "stream": True,  # 流式输出
            # "max_tokens": 20480,  # 最大生成 token 数
            "temperature": 0.7,  # 采样温度
            "top_p": 0.8,  # nucleus sampling
            "presence_penalty": 1.5,  # 存在惩罚
            "seed": None,  # 随机种子
            # vLLM 扩展参数
            "extra_body": {
                "top_k": 20,  # top-k sampling
                "min_p": 0.0,  # min-p sampling
                "repetition_penalty": 1.0,  # 重复惩罚
                # Qwen chat template 参数
                "chat_template_kwargs": {
                    "enable_thinking": enable_thinking,  # 是否开启 thinking
                },
                # 多模态 processor 参数
                "mm_processor_kwargs": {
                    "fps": fps,  # 视频抽帧率
                    "do_sample_frames": True,  # 视频随机抽帧
                },
            },
        }

        # if json_mode:
        #     params["response_format"] = {
        #         "type": "json_object"
        #     }

        return params

    def _stream_response(
        self, response, thinking=False
    ) -> Result[tuple[str, float], Exception]:
        """
        处理流式输出，支持 vLLM 思考链 (reasoning_content)
        返回: Result[(最终内容, 思考内容, 首次 token 时间), 异常]
        """
        if not self.silent:
            rprint(f"\n[bold blue]模型: {self.model}[/bold blue] 正在响应...")

        full_content = []
        full_reasoning = []
        first_token_time = None
        last_token_time = time.time()

        has_printed_reasoning_header = False
        has_printed_content_header = False

        try:
            for chunk in response:
                now = time.time()
                if now - last_token_time > self.timeout:
                    return err(TimeoutError("LLM streaming 长时间无响应"))

                if not chunk.choices:
                    continue

                delta = chunk.choices[0].delta

                # rprint(delta)

                # 1. 处理思考内容 (Reasoning)
                # vLLM 或部分兼容 DeepSeek 的后端使用此字段
                reasoning = getattr(delta, "reasoning", None)
                if reasoning:
                    if first_token_time is None:
                        first_token_time = time.time()

                    if not self.silent:
                        if not has_printed_reasoning_header:
                            rprint("\n[bold magenta]> 思考过程:[/bold magenta]")
                            has_printed_reasoning_header = True
                        rprint(
                            f"[italic magenta]{reasoning}[/italic magenta]",
                            end="",
                            flush=True,
                        )

                    full_reasoning.append(reasoning)
                    last_token_time = time.time()
                    continue  # 如果有思考内容，通常这一 chunk 不会有 content

                # 2. 处理正式内容 (Content)
                content = delta.content or ""
                if content:
                    if first_token_time is None:
                        first_token_time = time.time()

                    if not self.silent:
                        if not has_printed_content_header:
                            # 如果之前有思考，换个行；如果没有，直接打印头部
                            prefix = (
                                "\n\n[bold green]> 正式回答:[/bold green]\n"
                                if has_printed_reasoning_header
                                else "\n[bold green]> 回答:[/bold green]\n"
                            )
                            rprint(prefix)
                            has_printed_content_header = True
                        rprint(content, end="", flush=True)

                    full_content.append(content)
                    last_token_time = time.time()

        except Exception as e:
            return err(e)

        if not self.silent:
            rprint("\n" + "—" * 50 + "\n")

        final_text = "".join(full_content)
        final_reasoning = "".join(full_reasoning)

        if (
            not thinking and final_text == ""
        ):  # 有时候, 关掉思考会把正文输出到 reasoning 中, 此处给服务端擦屁股
            final_text = final_reasoning

        return ok((final_text, first_token_time or time.time()))

    # ===================== 核心功能函数 =====================
    def chat(
        self,
        user_input: str,
        img_base64: str | None = None,
        json_mode=False,
        thinking=False,
        use_history=False,
    ) -> Result[str, Exception]:
        """普通聊天接口，全面接入 Result 处理流程"""
        msg_content = self._build_message_content(user_input, img_base64)
        messages = self._build_messages(msg_content, use_history)
        params = self._build_api_params(messages, json_mode, thinking)

        try:
            response = self.client.chat.completions.create(**params)
        except Exception as e:
            return err(e)

        stream_res = self._stream_response(response, thinking)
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

    def chat_with_messages(
        self,
        messages: list[dict],
        json_mode: bool = False,
        thinking=False,
        fps: float = 1.0,
    ) -> Result[str, Exception]:
        params = self._build_api_params(messages, json_mode, thinking, fps)

        try:
            response = self.client.chat.completions.create(**params)
        except Exception as e:
            return err(e)

        stream_res = self._stream_response(response, thinking)
        if stream_res.is_err():
            return err(stream_res.unwrap_err())

        text, _ = stream_res.unwrap()

        # if json_mode:
        #     return self.extract_json(text)

        return ok(text)

    def clear_history(self):
        """清除对话历史"""
        self.conversation = [self.conversation[0]]


if __name__ == "__main__":
    from mtx_qa.vlm.config import get_config, ModelID
    from mtx_qa.s3.client import MinioClient
    from mtx_qa.utils.parallel import parallel_map
    
    minio = MinioClient()
    
    # bot = ChatBot(get_config(ModelID.V5090), silent=False)
    bot = ChatBot(get_config(ModelID.V5090), silent=True)

    # 使用 Result 接口的最佳实践
    # res = bot.chat("你是谁, 冒泡排序python")
    # if res.is_ok():
    #     print(f"成功获取回答: {res.unwrap()}")
    # else:
    #     print(f"请求发生错误: {res.unwrap_err()}")

    def vlm_label_bottle(s3_path: str):
        s3_url = minio.gen_presigned_url(s3_path)

        msgs = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "video_url",
                        "video_url": {
                            "url": s3_url
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            },
        ]
        
        res = bot.chat_with_messages(msgs, fps=1)
        if res.is_ok():
            print(f"成功获取回答 {s3_path.split('/')[-1]}")
            res_json = bot.json_loads(res.unwrap())
            if res_json.is_ok():
                ret_dict = {"name": Path(s3_path).name,"video_path": s3_path}
                ret_dict.update(res_json.unwrap())
                return ret_dict
            else:
                print(f"请求发生错误: {res_json.unwrap_err()}")
                return None
        else:
            print(f"请求发生错误: {res.unwrap_err()}")
            return None
    
    
    # 构建消息列表
    with open("tmp/prompt_template_actions.txt", "r") as f:
        prompt = f.read()

    s3_dir = "test/n78/"
    files = minio.list_files(s3_dir)
    rprint(files)
    
    results = parallel_map(
        vlm_label_bottle,
        files,
        num_workers=96,
        show_progress=True,
        per_task_timeout=60,
    )

    results = [r for r in results if r is not None]
    results.sort(key=lambda x: x.get("name", "\uffff"))

    # 保存结果到 JSON 文件
    json_str = json.dumps(results, ensure_ascii=False, indent=4)
    with open("tmp/n78_bottle.json", "w") as f:
        f.write(json_str)
        print(f"已保存 {len(results)} 条结果到 tmp/n78_bottle.json")
    