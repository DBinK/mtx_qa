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
    # connect_args={"check_same_thread": False},  # 多线程 worker 必备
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