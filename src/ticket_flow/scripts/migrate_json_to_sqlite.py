from ticket_flow.sqlite_storage import SqliteTicketStorage, DB_FILE
from ticket_flow.storage import TicketStorage, DATA_FILE


def main() -> int:
    old = TicketStorage(DATA_FILE)
    tickets = old.load_all()
    new = SqliteTicketStorage(DB_FILE)
    for t in tickets:
        new.conn.execute(
            "INSERT INTO tickets(id, title, status, priority, assignee, creator, created_at) VALUES(?, ?, ?, ?, ?, ?, ?)",
            (t.id, t.title, t.status.value, t.priority.value, t.assignee, t.creator, t.created_at)
        )
        new.conn.commit()
    print(f"[OK] #成功迁移{len(tickets)}条工单到SQLite数据库 {DB_FILE}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())