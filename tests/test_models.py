from datetime import datetime

import pytest

from ticket_flow.models import Priority, Status, Ticket


class TestTicketDefaults:
    def test_required_fields_only(self):
        """只传必填字段时，其余字段应使用默认值"""
        t = Ticket(id=1, title="登录按钮失效")
        assert t.id == 1
        assert t.title == "登录按钮失效"
        assert t.status is Status.OPEN
        assert t.priority is Priority.MEDIUM
        assert t.assignee == ""
        assert t.creator == ""

    def test_created_at_is_auto_generated(self):
        """不传 created_at 时，应自动生成 YYYY-MM-DD HH:MM:SS 格式的时间"""
        t = Ticket(id=1, title="标题")
        datetime.strptime(t.created_at, "%Y-%m-%d %H:%M:%S")


class TestToDict:
    def test_enums_serialized_to_strings(self):
        """枚举应序列化成其 value（字符串），而不是 Enum 对象"""
        t = Ticket(
            id=1,
            title="标题",
            status=Status.CLOSED,
            priority=Priority.HIGH,
            assignee="张三",
        )
        d = t.to_dict()
        assert d["status"] == "closed"
        assert d["priority"] == "high"
        assert d["assignee"] == "张三"
        assert d["id"] == 1
        assert d["title"] == "标题"
        assert d["created_at"]

    def test_returns_plain_dict(self):
        t = Ticket(id=1, title="标题")
        assert isinstance(t.to_dict(), dict)


class TestFromDict:
    def test_missing_required_fields_raises(self):
        """缺 id 或 title 时应抛出 ValueError"""
        with pytest.raises(ValueError):
            Ticket.from_dict({"title": "缺少 id"})
        with pytest.raises(ValueError):
            Ticket.from_dict({"id": 1})

    def test_round_trip(self):
        """to_dict 之后 from_dict 应还原出等价对象"""
        t = Ticket(
            id=1,
            title="标题",
            status=Status.IN_PROGRESS,
            priority=Priority.LOW,
            assignee="李四",
            creator="王五",
        )
        t2 = Ticket.from_dict(t.to_dict())
        assert t2 == t

    def test_missing_status_and_priority_use_defaults(self):
        """缺 status/priority 时，应像构造器一样落到默认值"""
        t = Ticket.from_dict({"id": 1, "title": "标题"})
        assert t.status is Status.OPEN
        assert t.priority is Priority.MEDIUM
