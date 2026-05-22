import csv
import json
import threading
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue
from typing import Literal, Protocol, runtime_checkable

# ---------- 策略接口 ----------

@runtime_checkable
class DataWriter(Protocol):
    """定义写入器的协议"""
    def open(self, path: Path) -> None: ...
    def write(self, item: dict[str, object]) -> None: ...
    def flush(self) -> None: ...
    def close(self) -> None: ...


# ---------- 具体策略实现 ----------

class JsonlWriter:
    def __init__(self) -> None:
        self.file = None

    def open(self, path: Path) -> None:
        # buffering=1 开启行缓冲，遇到换行符自动刷盘
        self.file = path.open("a", encoding="utf-8", buffering=1)

    def write(self, item: dict[str, object]) -> None:
        if self.file:
            self.file.write(json.dumps(item, ensure_ascii=False) + "\n")

    def flush(self) -> None:
        if self.file:
            self.file.flush()

    def close(self) -> None:
        if self.file:
            self.file.close()


class CsvWriter:
    def __init__(
        self, 
        fieldnames: list[str], 
        auto_header: bool = True,
        extrasaction: Literal['raise', 'ignore'] = "raise",
        encoding: str = "utf-8"
    ):
        self.fieldnames = fieldnames
        self.auto_header = auto_header
        self.extrasaction: Literal['raise', 'ignore'] = extrasaction
        self.encoding = encoding
        self._writer = None
        self.file = None

    def open(self, path: Path) -> None:
        # CSV 同样开启行缓冲
        self.file = path.open("a", newline="", encoding=self.encoding, buffering=1)
        self._writer = csv.DictWriter(
            self.file, 
            fieldnames=self.fieldnames,
            extrasaction=self.extrasaction
        )
        
        if self.auto_header and self.file.tell() == 0:
            self._writer.writeheader()
            self.flush()

    def write(self, item: dict[str, object]) -> None:
        if self._writer:
            try:
                self._writer.writerow(item)
            except ValueError as e:
                print(f"CSV 写入失败: {e} | 数据: {item}")

    def flush(self) -> None:
        if self.file:
            self.file.flush()

    def close(self) -> None:
        if self.file:
            self.file.close()


# ---------- 核心控制器 ----------

class Recorder:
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

        if self.auto_timestamp and isinstance(self.writer, CsvWriter):
            if "timestamp" not in self.writer.fieldnames:
                self.writer.fieldnames.insert(0, "timestamp")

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
            data = {**data, "timestamp": datetime.now().isoformat()}
        self.queue.put(data)

    def _worker(self) -> None:
        self.writer.open(self.path)
        try:
            while not (self._stop_event.is_set() and self.queue.empty()):
                try:
                    # 较短的超时时间，以便能快速响应 flush 逻辑
                    item = self.queue.get(timeout=0.1)
                    self.writer.write(item)
                    self.queue.task_done()
                    
                    # 核心逻辑：如果当前队列已经写完了，立即执行一次物理刷新
                    if self.queue.empty():
                        self.writer.flush()
                        
                except Empty:
                    continue
        finally:
            self.writer.close()

    def close(self) -> None:
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join()


# ---------- 使用示例 ----------
if __name__ == "__main__":
    from rich import print as rprint
    
    # 示例：使用 JSONL 写入器
    # recorder = Recorder("logs/data.jsonl", writer=JsonlWriter(), auto_timestamp=True)
    
    # 示例：使用 CSV 写入器
    csv_logic = CsvWriter(fieldnames=["id", "value", "timestamp"])
    recorder = Recorder("logs/data.csv", writer=csv_logic, auto_timestamp=True)

    for i in range(10):
        recorder.record({"id": i, "value": i * 10})
        # 即使这里没有 close，只要数据发送完毕，_worker 也会因为 queue.empty() 执行 flush
    
    recorder.close()
    rprint("[bold green]数据已实时保存并安全关闭[/bold green]")