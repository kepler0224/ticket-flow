
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum


class Status(Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


class Priority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

@dataclass
class Ticket():
    id: int
    title: str
    status: Status = Status.OPEN
    priority: Priority = Priority.MEDIUM
    assignee: str = ""
    creator: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def to_dict(self):
        d = asdict(self)
        d['status'] = self.status.value
        d['priority'] = self.priority.value
        return d

    @classmethod
    def from_dict(cls, data: dict):
        if "id" not in data or "title" not in data:
            raise ValueError("Missing required fields: 'id' and 'title' are required.")
        kwargs = {"id": data["id"], "title": data["title"]}
        # 只把字典里实际存在的字段传进构造器，
        # 缺失的字段（含 created_at）才能落到 dataclass 的默认值/default_factory 上。
        if "status" in data:
            kwargs["status"] = Status(data["status"])
        if "priority" in data:
            kwargs["priority"] = Priority(data["priority"])
        if "assignee" in data:
            kwargs["assignee"] = data["assignee"]
        if "creator" in data:
            kwargs["creator"] = data["creator"]
        if "created_at" in data:
            kwargs["created_at"] = data["created_at"]
        return cls(**kwargs)
    