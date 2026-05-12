import json
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

import requests
from rich import print as rprint

from mtx_qa.utils.log import logger


class SynaDataClient:
    def __init__(self, base_url: str, username: str, password: str):
        """
        初始化 SynaFlowClient 客户端
        Args:
            base_url: SynaData 服务器的 URL
            username: 用户名
            password: 密码
        """
        self.base_url = base_url.rstrip('/')
        self.username = username
        self.password = password
        
        # 使用 Session 对象管理会话（Cookie, Connection-Pool）
        self.session = requests.Session()
        self.token = None
        self._lock = threading.Lock()  # 添加锁
        self.login()  # 初始化时自动登录


    def login(self) -> bool:
        """
        执行登录并自动配置 Session Header
        Returns:
            bool: 登录成功返回 True, 否则返回 False
        """
        with self._lock:  # 确保登录过程是线程安全的
            # ... 原有的登录代码 ...
            url = f"{self.base_url}/auth/login"
            payload = {
                'username': self.username,
                'password': self.password
            }
            headers = {'Content-Type': 'application/x-www-form-urlencoded'}

            try:
                logger.debug(f"正在登录: {url} ...")
                response = self.session.post(url, data=payload, headers=headers, timeout=30)
                response.raise_for_status()
                data = response.json()
                self.token = data.get("access_token")

                if self.token:
                    # 登录成功后，将 Token 更新到 session 的全局 header 中
                    self.session.headers.update({"Authorization": f"Bearer {self.token}"})
                    logger.success(f"获取token成功: {self.token[:5]}")
                    return True
                else:
                    logger.error("获取token失败")
                    return False

            except requests.exceptions.RequestException as e:
                logger.error(f"token获取错误: {e}")
                return False

    def _ensure_auth(self):
        with self._lock:  # 确保认证检查是线程安全的
            if not self.token:
                logger.warning("未登录, 正在调用 login()...")
                self.login()

    def get_workers(self) -> list:
        """
        列出所有可用的 worker
        Return:
            list: 可用的 worker 列表
        Raises:
            requests.exceptions.RequestException: 网络或 HTTP 错误
            ValueError: 服务器返回非预期数据（如无 JSON 或格式错误）
        """
        self._ensure_auth()
        url = f"{self.base_url}/admin/workers"

        try:
            logger.info(f"正在获取可用 Worker 列表: {url} ...")
            response = self.session.get(url)
            response.raise_for_status()
            workers_data: list = response.json()
            logger.success("成功获取 Worker 列表。")
            return workers_data

        except requests.exceptions.RequestException as e:
            logger.error(f"获取 Worker 列表失败: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"服务器响应: {e.response.status_code} - {e.response.text}")
            raise  # 重新抛出原始异常


    def get_avail_workers(self) -> dict:
        """
        获取可用的 worker 列表 (详细版)
        Return:
            dict: 可用的 worker 列表
        Raises:
            requests.exceptions.RequestException: 网络或 HTTP 错误
            ValueError: 服务器返回非预期数据
        """
        self._ensure_auth()
        url = f"{self.base_url}/api/workers/get_avail_workers"

        try:
            logger.info(f"正在获取可用 Worker 列表: {url} ...")
            response = self.session.get(url)
            response.raise_for_status()
            workers_data: dict = response.json()
            logger.success("成功获取 Worker 列表。")
            return workers_data

        except requests.exceptions.RequestException as e:
            logger.error(f"获取 Worker 列表失败: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"服务器响应: {e.response.status_code} - {e.response.text}")
            raise


    def run_worker(self, worker_name: str, video_path: Path | str, additional_params: dict) -> str:
        """
        上传视频并运行 Worker
        Args:
            worker_name: worker 名称
            video_path: 视频文件路径
            additional_params: 额外的参数
        Return:
            str: 成功返回 task_id
        Raises:
            FileNotFoundError: 视频文件不存在
            requests.exceptions.RequestException: 网络或 HTTP 错误
            ValueError: 服务器未返回 task_id 或返回无效 JSON
        """
        self._ensure_auth()

        video_path = Path(video_path)

        if not video_path.exists():
            logger.error(f"错误: 文件不存在 {video_path}")
            raise FileNotFoundError(f"视频文件不存在: {video_path}")

        url = f"{self.base_url}/api/workers/run"
        
        data = {
            'worker_name': worker_name,
            'params': json.dumps(additional_params) if additional_params else "{}"
        }

        try:
            logger.info(f"正在上传视频: {video_path.name} ...")
            with open(video_path, 'rb') as f:
                files = {
                    'file': (video_path.name, f, 'video/mp4')
                }
                response = self.session.post(url, data=data, files=files, timeout=300)
                
            response.raise_for_status()
            result: dict = response.json()
            
            task_id = result.get('task_id')
            if task_id:
                logger.success(f"{video_path.name} 任务提交成功, 获得 task_id: {task_id}")
                return task_id
            else:
                logger.error(f"{video_path.name} 提交成功但未返回 task_id: {result}")
                raise ValueError(f"服务器未返回 task_id，响应内容: {result}")

        except requests.exceptions.RequestException as e:
            logger.error(f"{video_path.name} 任务提交失败: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"服务器响应: {e.response.text}")
            raise

    def get_task_status(self, task_id: str) -> dict:
        """
        查询任务状态
        Args:
            task_id: 任务 ID
        Return:
            dict: 任务状态
        Raises:
            requests.exceptions.RequestException: 网络或 HTTP 错误
            ValueError: 服务器返回无效 JSON
        """
        url = f"{self.base_url}/api/workers/get_task_status"
        params = {
            "worker_name": "任意字符串",  # 服务端 bug workaround
            "task_id": task_id,
        }

        try:
            response = self.session.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"{task_id[:5]} 获取状态失败: {e}")
            raise

    def get_results(self, worker_name: str, task_id: str, save_path: Path | str) -> bool:
        """
        获取结果并保存为文件
        Args:
            worker_name: worker 名称
            task_id: 任务 ID
            save_path: 保存路径
        Return:
            bool: 成功返回 True, 否则返回 False
        """
        save_path = Path(save_path)
        url = f"{self.base_url}/api/workers/get_results"
        params = {'worker_name': worker_name, 'task_id': task_id}

        try:
            logger.debug(f"正在下载结果到: {save_path} ...")
            with self.session.get(url, params=params, stream=True) as response:
                response.raise_for_status()

                # 自动创建文件夹 
                directory = save_path.parent
                if directory:
                    directory.mkdir(parents=True, exist_ok=True)

                # 开始写入文件
                with open(save_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            
            logger.success(f"{task_id[:5]} 任务下载成功, 已保存到: {save_path}")
            return True

        except requests.exceptions.RequestException as e:
            logger.error(f"{save_path.name} {task_id[:5]} 下载结果失败: {e}")
            return False
        
        except OSError as e:
            logger.error(f"{save_path.name} {task_id[:5]} 文件写入失败: {e}")
            return False


    def process_video_workflow(
        self,
        worker_name: str,
        video_path: Path | str,
        save_path:  Path | str,
        params: dict,
        poll_interval: int = 1,  # 轮询间隔秒数
        timeout_sec: int = 600_000,  # 任务超时秒数
        slience: bool = False,
        status_callback: Callable | None = None  # 回调函数, 用于状态更新
    ) -> dict:
        """
        全自动流程：登录(如需) -> 上传 -> 轮询 -> 获取结果
        Args:
            worker_name: worker 名称
            video_path: 视频文件路径
            save_path: 保存路径
            params: 额外的参数
            poll_interval: 轮询间隔秒数
            timeout_sec: 任务超时秒数
            slience: 是否静默输出
            status_callback: 回调函数, 用于状态更新
        Return:
            dict: 任务状态
        """
        # 辅助函数：安全调用回调
        def report(msg: dict):
            if status_callback:
                status_callback(msg)
            # elif not slience:
            #     logger.info(msg)
            #     rprint(msg)
            # rprint(msg)

        self._ensure_auth()

        video_path = Path(video_path)
        save_path = Path(save_path)

        # 初始化统一的状态消息字典
        task_status_msg = {
            "task_id": None,
            "worker": worker_name,
            "status": "start",     # 初始化为 start
            "created_at": None, 
            "updated_at": None,  
            "input_uri": None,
            "result_uri": None,
            "params": params,
            "video_path": video_path.as_posix(),
            "save_path": save_path.as_posix(),
            "elapsed_time": 0,
        }

        # report(task_status_msg)

        # 2. 提交任务
        task_id = self.run_worker(worker_name, video_path, params)
        if not task_id:
            task_status_msg.update({
                "success": False,
                "error": "Failed to submit task"
            })
            return task_status_msg

        # 更新任务ID
        task_status_msg.update({"status": "submitted", "task_id": task_id})
        # report(task_status_msg)

        # 3. 循环轮询状态
        start_time = time.time()
        while True:
            time.sleep(poll_interval)
            status_data = self.get_task_status( task_id)
            if not status_data:
                continue
            status = status_data.get('status')
            
            # rprint(status_data)
    
            elapsed_time = time.time() - start_time

            task_status_msg.update({"elapsed_time": round(elapsed_time, 0)})
            task_status_msg.update(status_data)
            # report(task_status_msg)

            if not slience:  # 输出进度信息
                logger.opt(raw=True).info(f"\rtask_id: {task_id[:5]}... [{status}], 已运行 {elapsed_time:.0f} 秒")

            # 超时检测
            if elapsed_time > timeout_sec:
                print("")  # 清除进度信息
                logger.info(f"\n已超时 ({timeout_sec}秒), 正在停止轮询...")
                logger.error(f"任务超时: 已运行 {elapsed_time:.1f}秒, 超过最大允许时间 {timeout_sec}秒")
                task_status_msg.update({
                    "success": False,
                    "error": f"Timeout: Task ran for {elapsed_time:.1f}s exceeding max allowed time {timeout_sec}s"
                })
                task_status_msg.update(status_data)
                report(task_status_msg)
                return task_status_msg

            # 任务完成/失败逻辑
            if status == "finished":
                print("")  # 清除进度信息
                logger.success(f"任务完成, 用时: {elapsed_time:.1f}秒")
                result = self.get_results(worker_name, task_id,save_path)
                task_status_msg.update({
                    "success": True,
                    "result": result
                })
                task_status_msg.update(status_data)
                report(task_status_msg)
                return task_status_msg
            
            elif status == "failed":
                print("")  # 清除进度信息
                logger.error(f"任务失败: {status_data}, 已运行 {elapsed_time:.1f}秒")
                task_status_msg.update({
                    "success": False,
                    "error": f"Task failed: {status_data}"
                })
                task_status_msg.update(status_data)
                report(task_status_msg)
                return task_status_msg
            

if __name__ == "__main__":
    import os

    from dotenv import load_dotenv
    from rich import print as rprint

    load_dotenv(override=True)

    # 配置信息
    BASE_URL = "http://117.50.250.215:8000"
    USER = os.getenv("SYNADATA_USERNAME")
    PWD = os.getenv("SYNADATA_PASSWORD")
    assert USER is not None, "请在 .env 中设置 SYNADATA_USERNAME"
    assert PWD is not None, "请在 .env 中设置 SYNADATA_PASSWORD"

    client = SynaDataClient(BASE_URL, USER, PWD)

    # 查询信息
    # workers_data = client.get_workers()
    # rprint(workers_data)

    # workers_all_data = client.get_avail_workers()
    # rprint(workers_all_data)

    # status = client.get_task_status("91b82d943d36492ca32d04ed6cda10ca")
    # rprint(status)

    # status = client.get_results("ssdf", "db57de29121e4debbbdd7d228d28c9a1", "./tmp/test.zip")

    # 运行任务
    WORKER = "motionx-fast-worker"
    PARAMS: dict = {"fps": "30", "render_video": "1", "output_format": "zip"}

    FILE_PATH = "/data/source/test_n100/1_Fight2_1148_n51/1_Fight2_1148_idx0001_000008-000028.mp4"
    SAVE_PATH = "results/motionx/1_走路01_52_idx0001_000023.zip"

    final_result = client.process_video_workflow(WORKER, FILE_PATH, save_path=SAVE_PATH, params=PARAMS)
    
    # from codetiming import Timer
    
    # url = "http://117.50.250.215:8000/api/workers/get_task_status"
    # params = {
    #     "worker_name": "sd",
    #     "task_id": "91b82d943d36492ca32d04ed6cda10ca"
    # }

    # while True:
    #     with Timer(text="tick 总耗时: {:.3f}s"):
            
    #         # response = requests.get(url, params=params, headers={"accept": "application/json"})
    #         # rprint(response.json())
    #         response = client.get_task_status("91b82d943d36492ca32d04ed6cda10ca")
    #         rprint(response)
    #         time.sleep(0.01)
