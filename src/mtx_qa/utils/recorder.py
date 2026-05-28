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

class DebugWriter:
    """调试写入器，不实际落盘，仅在内存中记录数据"""

    def __init__(self, verbose: bool = False) -> None:
        self.records: list[dict[str, object]] = []
        self._opened = False
        self.verbose = verbose

    def open(self, path: Path) -> None:
        self._opened = True
        if self.verbose:
            print(f"[DebugWriter] 打开文件: {path}")

    def write(self, item: dict[str, object]) -> None:
        if self._opened:
            self.records.append(item)
            if self.verbose:
                print(f"[DebugWriter] 写入: {item}")
        else:
            print(f"[DebugWriter] 警告: 未打开文件，无法写入: {item}") if self.verbose else None

    def flush(self) -> None:
        if self.verbose:
            print(f"[DebugWriter] flush {len(self.records)} 条记录")

    def close(self) -> None:
        if self.verbose:
            print(f"[DebugWriter] 关闭，写入 {len(self.records)} 条记录")
        self._opened = False

        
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
        fieldnames: list[str] | None = None, 
        auto_header: bool = True,
        extrasaction: Literal['raise', 'ignore'] = "raise",
        encoding: str = "utf-8"
    ):
        self.fieldnames: list[str] = fieldnames if fieldnames is not None else []
        self.auto_header = auto_header
        self.extrasaction: Literal['raise', 'ignore'] = extrasaction
        self.encoding = encoding
        self._writer: csv.DictWriter | None = None
        self.file = None
        self._opened = False

    def open(self, path: Path) -> None:
        self.file = path.open("a", newline="", encoding=self.encoding, buffering=1)
        self._opened = True
        if self.file.tell() == 0:
            self._writer = None
        else:
            self._ensure_writer()

    def _ensure_writer(self) -> None:
        if self._writer is None:
            if not self.fieldnames or self.file is None:
                return
            self._writer = csv.DictWriter(
                self.file,
                fieldnames=self.fieldnames,
                extrasaction=self.extrasaction
            )
            if self.auto_header:
                self._writer.writeheader()

    def _append_field_header(self, new_fields: list[str]) -> None:
        if not new_fields or self.file is None:
            return
        self.file.seek(0, 2)
        self.file.write(",".join(new_fields) + "\n")
        self.file.flush()

    def write(self, item: dict[str, object]) -> None:
        if not self._opened:
            return
        serialized = {k: str(v) if not isinstance(v, str) else v for k, v in item.items()}
        if self._writer is None:
            self.fieldnames = list(serialized.keys())
            self._ensure_writer()
            if self._writer is None:
                return
        extra = [k for k in serialized if k not in self.fieldnames]
        if extra:
            self._append_field_header(extra)
            self.fieldnames.extend(extra)
            assert self.file is not None
            self._writer = csv.DictWriter(
                self.file,
                fieldnames=self.fieldnames,
                extrasaction=self.extrasaction
            )
        try:
            self._writer.writerow(serialized)
        except ValueError as e:
            print(f"CSV 写入失败: {e} | 数据: {serialized}")

    def flush(self) -> None:
        if self.file:
            self.file.flush()

    def close(self) -> None:
        if self.file:
            self.file.close()
            print(f"[CsvWriter] 关闭文件: {self.file.name}")


# ---------- 核心控制器 ----------

class Recorder:
    def __init__(
        self, 
        path: str | Path, 
        writer: DataWriter = JsonlWriter(),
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

    def _inject_timestamp(self) -> None:
        if self.auto_timestamp and isinstance(self.writer, CsvWriter):
            if "timestamp" not in self.writer.fieldnames:
                self.writer.fieldnames.insert(0, "timestamp")

    def _handle_backup(self, auto_backup: bool) -> None:
        if not self.path.exists():
            return
        
        if auto_backup:
            suffix = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = self.path.with_suffix(f".{suffix}{self.path.suffix}")
            self.path.rename(backup_path)
        else:
            self.path.unlink()

    def record(self, data: dict[str, object], verbose: bool = False) -> None:
        if self.auto_timestamp and "timestamp" not in data:
            data = {**data, "timestamp": datetime.now().isoformat()}
        self.queue.put(data)
        if verbose:
            print(data)

    def _worker(self) -> None:
        self.writer.open(self.path)
        self._inject_timestamp()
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

    def __enter__(self) -> "Recorder":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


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