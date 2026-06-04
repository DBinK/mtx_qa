import json
import time
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.engine import Engine


class Database:
    def __init__(
        self,
        db_path: str | Path,
        backup: bool = True,
        *,
        echo: bool = False,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        if backup:
            self.auto_backup(self.db_path)

        self.db_url = f"sqlite:///{self.db_path}"

        self.engine: Engine = create_engine(
            self.db_url,
            echo=echo,
            connect_args={
                "check_same_thread": False,
                "timeout": 60,
                
            },
            json_serializer=lambda obj: json.dumps(
                obj,
                ensure_ascii=False,
            ),
            # --- 核心参数调整 ---
            pool_size=120,              # 依然对齐 64 线程，保证“人手一个”基础连接
            max_overflow=64,           # 从 128 缩减至 32。总连接数 96 足够应对峰值，且不会让 SQLite 负载过重
            pool_timeout=60,           # 等待连接的最长时间，45s 是个比较合理的阈值
            
            # --- 稳定性增强 ---
            pool_pre_ping=True,        # 取出连接前先检查，防止“坏死连接”
            pool_recycle=1800,         # 从 3600 缩短至 1800 (30min)，更频繁地回收连接，防止 SQLite 句柄老化
        )

        self._initialized = False
    
    def auto_backup(self, db_path: Path):
        if not db_path.exists():
            return
        bak_dir = db_path.parent / "bak"
        bak_dir.mkdir(parents=True, exist_ok=True)
        bak_name = f"{db_path.name}_{time.strftime('%m%d_%H%M%S')}.db"
        shutil.copy(db_path, bak_dir / bak_name)
        
        print(f"数据库已自动备份到 {bak_dir / bak_name}")

    def init_db(self) -> None:
        """初始化数据库与 WAL 模式"""

        if self._initialized:
            return

        SQLModel.metadata.create_all(self.engine)

        with self.engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA journal_mode=WAL;")
            conn.exec_driver_sql("PRAGMA synchronous=NORMAL;")
            conn.exec_driver_sql("PRAGMA cache_size=-64000;")
            conn.exec_driver_sql("PRAGMA temp_store=MEMORY;")

        self._initialized = True

    @contextmanager
    def session(self) -> Iterator[Session]:
        """上下文 Session"""

        self.init_db()

        with Session(
            bind=self.engine,
            expire_on_commit=False,
        ) as session:
            yield session

    def create_session(self) -> Session:
        """直接创建 Session，调用者负责关闭"""

        self.init_db()
        return Session(self.engine)

def create_session(
    db_path: str | Path = "./data/db/tasks.db",
) -> Session:
    
    return Database(db_path).create_session()