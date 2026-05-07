import json
from pathlib import Path

from sqlmodel import SQLModel, create_engine, Session
from contextlib import contextmanager

# 使用 pathlib 确保数据目录存在
DB_DIR = Path("data/db")
DB_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DB_DIR / "tasks.db"
DB_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DB_URL,
    echo=False,
    # echo=True,
    connect_args={"check_same_thread": False, "timeout": 30},  # 允许多线程访问
    json_serializer=lambda obj: json.dumps(obj, ensure_ascii=False)
)

def init_db():
    SQLModel.metadata.create_all(engine)
    # 启用 WAL 模式 - 使用底层连接执行原生 SQL
    with engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA journal_mode=WAL;")

@contextmanager
def get_session():
    with Session(engine) as session:
        init_db()
        yield session

def create_session() -> Session:
    """直接创建并返回一个 Session 对象，调用者负责管理其生命周期"""
    init_db()
    return Session(engine)