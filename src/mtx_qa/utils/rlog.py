
from pathlib import Path
import inspect
from datetime import datetime
from rich.console import Console
from rich import get_console
from rich import print as rprint 


class RichLogger:
    """模仿 loguru 格式的 Rich 日志记录器，兼容进度条"""
    
    def __init__(self, console: Console | None = None):
        self.console = console if console is not None else get_console()
    
    def _log(self, level: str, message: str, style: str = ""):
        # 获取调用者信息
        frame = inspect.currentframe()
        try:
            # 向上追溯2层：_log -> info/debug/error -> 实际调用处
            # 注意：原代码为 3 层，如果是直接调用 logger.info，2 层即可正确获取外层调用
            caller_frame = frame
            for _ in range(2):
                if caller_frame is None:
                    break
                caller_frame = caller_frame.f_back
            
            if caller_frame is None:
                func_name = "unknown"
                filename = "unknown"
                line_no = 0
            else:
                func_name = caller_frame.f_code.co_name
                filename = Path(caller_frame.f_code.co_filename).name
                line_no = caller_frame.f_lineno
        finally:
            del frame
        
        # 时间戳
        timestamp = datetime.now().strftime("%y.%m.%d %H:%M:%S.%f")[:-3]
        
        # 级别颜色
        level_colors = {
            "DEBUG": "green",
            "INFO": "cyan",
            "WARNING": "yellow",
            "ERROR": "red",
            "SUCCESS": "bold green",
        }
        level_color = level_colors.get(level, "white")
        level_display = f"[{level_color}]{level: <7}[/]"
        
        # 提前处理消息文本样式，避免影响外层拼接
        content = f"[{style}]{message}[/]" if style else message
        
        # 构建消息
        log_msg = (
            f"[green]{timestamp}[/] | "
            f"{level_display} | "
            f"[cyan]{func_name}[/] | [cyan]{filename}[/]:[cyan]{line_no}[/] - "
            f"{content}"
        )
        
        # 推荐使用 console.print 以支持 rich 标签颜色
        self.console.print(log_msg, markup=True, soft_wrap=True)
        
        # self.console.log(log_msg, markup=True, emoji=False)
        # self.console.print(log_msg, markup=True, soft_wrap=True)
        # print(log_msg)
    
    def debug(self, message: str, **kwargs):
        self._log("DEBUG", message, **kwargs)
    
    def info(self, message: str, **kwargs):
        self._log("INFO", message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        self._log("WARNING", message, **kwargs)
    
    def error(self, message: str, **kwargs):
        self._log("ERROR", message, **kwargs)
    
    def success(self, message: str, **kwargs):
        self._log("SUCCESS", message, **kwargs)


logger = RichLogger()

# msg = "test"
# logger.debug(msg)
# logger.info(msg)
# logger.warning(msg)
# logger.error(msg)
# logger.success(msg)

__all__ = ["logger"]