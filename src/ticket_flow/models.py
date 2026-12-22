
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Self, Any


class Status(Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class Priority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

@dataclass
class Project:
    id: int
    name: str
    description: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def __post_init__(self) -> None:
        if self.name.strip() == "":
            raise ValueError("Project Name不能为空")


    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        if "id" not in data or "name" not in data:
            raise ValueError("Missing required fields: 'id' and 'name' are required.")
        kwargs = {"id": data["id"], "name": data["name"]}
        if "description" in data:
            kwargs["description"] = data["description"]
        if "created_at" in data:
            kwargs["created_at"] = data["created_at"]
        return cls(**kwargs)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Comment:
    id: int
    ticket_id: int
    author: str
    content: str
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def __post_init__(self) -> None:
        if self.author.strip() == "":
            raise ValueError("Author不能为空")
        if self.content.strip() == "":
            raise ValueError("评论内容不能为空")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        required = ("id", "ticket_id", "author", "content")
        missing = [k for k in required if k not in data]
        if missing:
            raise ValueError("Missing required fields: ','.join(missing) are required")
        kwargs = {"id": data["id"], 
                  "ticket_id": data["ticket_id"],
                  "author": data["author"],
                  "content": data["content"]}

        if "created_at" in data:
            kwargs["created_at"] = data["created_at"]
        return cls(**kwargs)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)



@dataclass
class Ticket:
    id: int
    title: str
    status: Status = Status.OPEN
    priority: Priority = Priority.MEDIUM
    assignee: str = ""
    creator: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("标题不能为空")
        

    def __bool__(self) -> bool:
        return self.status is not Status.DONE   
    # 未完成的工单为真，这样if ticket:表示工单是否还没完成。True表示没完成，False表示完成了

    def __hash__(self) -> int:
        return hash(self.id)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d['status'] = self.status.value
        d['priority'] = self.priority.value
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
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
    