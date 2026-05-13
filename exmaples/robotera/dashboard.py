from mtx_qa.db.progress import ProgressView, ProgressCfg
from mtx_qa.db.schema import TaskStage

if __name__ == "__main__":
    cfg = ProgressCfg(
        db_path="./data/db/tasks.db",
        batch_id=None,
        stages=[TaskStage.META, TaskStage.VLM],
    )
    view = ProgressView(cfg)
    view.run()