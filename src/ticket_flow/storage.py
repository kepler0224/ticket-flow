
from pathlib import Path
import json
from .models import Priority, Ticket, Status


DATA_FILE = Path(__file__).resolve().parents[2] / "tickets.json"

class TicketNotFoundError(Exception):
    """按id找不到工单"""
    pass

class TicketStateError(Exception):
    """非法状态流转，例如把DONE状态的工单改成OPEN"""
    pass

class StorageError(Exception):
    """文件损坏，读写失败"""
    pass

class TicketStorage:
    """工单存储类，负责从文件中读写工单数据"""
    def __init__(self, path: Path = DATA_FILE):
        self.path = path

    def load_all(self):
        """从文件中加载所有工单"""
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if not isinstance(data, list):
                    raise StorageError("文件损坏，JSON内容不是列表")
                return data
        except FileNotFoundError:
            return []
        except json.JSONDecodeError:
            raise StorageError("文件损坏，无法解析 JSON")

    def save_all(self, tickets: list):
        """将所有工单保存到文件中"""
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(tickets, f, ensure_ascii=False, indent=4)

        except Exception as e:
            raise StorageError(f"保存失败: {e}")

    def next_id(self, tickets: list | None):
        """返回下一个可用的工单id"""
        if tickets is None:
            tickets = self.load_all()
        if not tickets:
            return 1
        max_id = max(ticket["id"] for ticket in tickets)
        return max_id + 1

    def add(self, title: str, priority: Priority=Priority.MEDIUM, assignee: str="", creator: str=""):
        """新增工单"""
        tickets = self.load_all()
        new_ticket = Ticket(
            id=self.next_id(tickets),
            title=title,
            priority=Priority(priority),
            assignee=assignee,
            creator=creator
        )
        tickets.append(new_ticket.to_dict())
        self.save_all(tickets)
        return new_ticket

    def get(self, ticket_id: int):
        """按id获取工单"""
        tickets = self.load_all()
        for ticket in tickets:
            if ticket["id"] == ticket_id:
                return Ticket.from_dict(ticket)
        raise TicketNotFoundError(f"找不到id为{ticket_id}的工单")

    def update_status(self, ticket_id: int, new_status: Status):
        """更新工单状态"""
        tickets = self.load_all()
        for i, ticket in enumerate(tickets):
            if ticket["id"] == ticket_id:
                current_status = Status(ticket["status"])
                # 简单的状态流转规则：只能按 OPEN -> IN_PROGRESS -> DONE 的顺序流转
                if (current_status == Status.OPEN and new_status == Status.IN_PROGRESS) or (current_status == Status.IN_PROGRESS and new_status == Status.DONE):
                    tickets[i]["status"] = new_status.value
                    self.save_all(tickets)
                    return None
                else:
                    raise TicketStateError(f"非法状态流转: {current_status.value} -> {new_status.value}")
        raise TicketNotFoundError(f"找不到id为{ticket_id}的工单")

    def delete(self, ticket_id: int):
        """删除工单"""
        tickets = self.load_all()
        for i, ticket in enumerate(tickets):
            if ticket["id"] == ticket_id:
                del tickets[i]
                self.save_all(tickets)
                return None
        raise TicketNotFoundError(f"找不到id为{ticket_id}的工单")