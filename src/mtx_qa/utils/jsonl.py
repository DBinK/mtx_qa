from pathlib import Path
import json
import queue
import threading
from queue import Queue
from datetime import datetime


class JsonlRecorder:
    def __init__(self, file_path: str | Path, auto_timestamp: bool = False, auto_backup: bool = True, maxsize: int = 0):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if self.file_path.exists():
            if auto_backup:
                self.file_path.rename(self.file_path.with_suffix(f".{datetime.now().strftime('%Y%m%d%H%M%S')}.jsonl"))
            else:
                self.file_path.unlink()

        self.auto_timestamp = auto_timestamp
        self.queue = Queue(maxsize=maxsize)

        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def record(self, data: dict):
        if self.auto_timestamp and "timestamp" not in data:
            data = dict(data)
            data["timestamp"] = datetime.now().isoformat()

        self.queue.put(data)

    def _worker(self):
        with self.file_path.open("a", encoding="utf-8") as f:
            while True:
                if self._stop_event.is_set() and self.queue.empty():
                    break

                try:
                    item = self.queue.get(timeout=0.2)
                except queue.Empty:
                    continue

                f.write(json.dumps(item, ensure_ascii=False) + "\n")
                self.queue.task_done()
                
    def close(self):
        self._stop_event.set()
        self._thread.join()
    

if __name__ == "__main__":
    recorder = JsonlRecorder("tmp/test.jsonl")
    recorder.record({"a": 1})
    recorder.record({"b": 2})
    recorder.record({"c": 3})
    recorder.record({"d": 4})
    recorder.record({"e": 5})
    recorder.record({"f": 6})
    recorder.record({"g": 7})