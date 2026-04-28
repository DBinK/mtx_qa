import json
import csv
import threading
from queue import Queue, Empty
from datetime import datetime
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable


# ---------- 策略接口 ----------

@runtime_checkable
class DataWriter(Protocol):
    """定义写入器的协议"""
    def open(self, path: Path) -> None: ...
    def write(self, item: dict[str, object]) -> None: ...
    def close(self) -> None: ...

# ---------- 具体策略实现 ----------

class JsonlWriter:
    def open(self, path: Path) -> None:
        self.file = path.open("a", encoding="utf-8")

    def write(self, item: dict[str, object]) -> None:
        self.file.write(json.dumps(item, ensure_ascii=False) + "\n")

    def close(self) -> None:
        self.file.close()


class CsvWriter:
    def __init__(
        self, 
        fieldnames: list[str], 
        auto_header: bool = True,
        extrasaction: Literal['raise', 'ignore'] = "raise",  # 默认严格，可选 "ignore"
        encoding: str = "utf-8"
    ):
        self.fieldnames = fieldnames
        self.auto_header = auto_header
        self.extrasaction: Literal['raise', 'ignore'] = extrasaction
        self.encoding = encoding
        self._writer = None
        self.file = None

    def open(self, path: Path) -> None:
        # 打开文件，newline="" 是 csv 模块的标准要求
        self.file = path.open("a", newline="", encoding=self.encoding)
        self._writer = csv.DictWriter(
            self.file, 
            fieldnames=self.fieldnames,
            extrasaction=self.extrasaction
        )
        
        # 仅在文件为空时写入表头
        if self.auto_header and self.file.tell() == 0:
            self._writer.writeheader()

    def write(self, item: dict[str, object]) -> None:
        if not self._writer:
            return
        
        try:
            self._writer.writerow(item)
        except ValueError as e:
            # 当 extrasaction="raise" 时，这里会捕获到多余字段的错误
            print(f"CSV 写入失败，字段不匹配: {e} | 数据: {item}")

    def close(self) -> None:
        if self.file:
            self.file.close()


# ---------- 核心控制器 (组合者) ----------

class AsyncRecorder:
    """异步记录器：组合不同的 Writer 实现"""
    def __init__(
        self, 
        path: str | Path, 
        writer: DataWriter,
        auto_backup: bool = True,
        maxsize: int = 0, 
        auto_timestamp: bool = False
    ):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.writer = writer
        self.auto_timestamp = auto_timestamp
        self.queue: Queue[dict[str, object]] = Queue(maxsize=maxsize)
        self._stop_event = threading.Event()

        self._handle_backup(auto_backup)

        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def _handle_backup(self, auto_backup: bool) -> None:
        if not self.path.exists():
            return
        
        if auto_backup:
            suffix = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = self.path.with_suffix(f".{suffix}{self.path.suffix}")
            self.path.rename(backup_path)
        else:
            self.path.unlink()

    def record(self, data: dict[str, object]) -> None:
        if self.auto_timestamp and "timestamp" not in data:
            # 浅拷贝避免污染外部字典
            data = {**data, "timestamp": datetime.now().isoformat()}
        self.queue.put(data)

    def _worker(self) -> None:
        self.writer.open(self.path)
        try:
            while True:
                if self._stop_event.is_set() and self.queue.empty():
                    break
                try:
                    item = self.queue.get(timeout=0.2)
                    self.writer.write(item)
                    self.queue.task_done()
                except Empty:
                    continue
        finally:
            self.writer.close()

    def close(self) -> None:
        self._stop_event.set()
        self._thread.join()

# ---------- 使用示例 ----------

if __name__ == "__main__":
    from rich import print as rprint

    # 组合 CSV 写入逻辑
    csv_logic = CsvWriter(fieldnames=["id", "value", "timestamp"])
    recorder = AsyncRecorder("logs/data.csv", writer=csv_logic, auto_timestamp=True)

    for i in range(10):
        recorder.record({"id": i, "value": i * 10})
    
    recorder.close()
    rprint("[green]记录完成[/green]")