import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.engine import Engine


class Database:
    def __init__(
        self,
        db_path: str | Path,
        *,
        echo: bool = False,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.db_url = f"sqlite:///{self.db_path}"

        self.engine: Engine = create_engine(
            self.db_url,
            echo=echo,
            connect_args={
                "check_same_thread": False,
                "timeout": 30,
            },
            json_serializer=lambda obj: json.dumps(
                obj,
                ensure_ascii=False,
            ),
        )

        self._initialized = False

    def init_db(self) -> None:
        """初始化数据库与 WAL 模式"""

        if self._initialized:
            return

        SQLModel.metadata.create_all(self.engine)

        with self.engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA journal_mode=WAL;")

        self._initialized = True

    @contextmanager
    def session(self) -> Iterator[Session]:
        """上下文 Session"""

        self.init_db()

        with Session(self.engine) as session:
            yield session

    def create_session(self) -> Session:
        """直接创建 Session，调用者负责关闭"""

        self.init_db()
        return Session(self.engine)

def create_session(
    db_path: str | Path = "./data/db/tasks.db",
) -> Session:
    
    return Database(db_path).create_session()