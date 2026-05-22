


from rich import print as rprint

from mtx_qa.custom.bridgedp.export import export_tasks, tasks_to_csv


if __name__ == "__main__":
    from rich import print as rprint  # 仍可保留用于结构化数据打印

    # 初始化全局对象
    db_path = "data/db/tasks.db"
    # db_path = "data/db/bakm/b7_260420.db"
    # db_path = "data/db/bakm/b8_260427.db"
    # db_path = "data/db/bakm/b9_260504.db"
    # db_path = "data/db/bakm/b10_260511.db"

    output_dir = "data/exports/"

    batch_id = -1  # 最新批次

    rets = export_tasks(db_path, -1)
    
    rprint(rets[:3])  # 仅打印前 3 条数据

    input("Press Enter to continue...")

    tasks_to_csv(rets, output_dir)