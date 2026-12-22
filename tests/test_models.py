from datetime import datetime

import pytest

from ticket_flow.models import Priority, Status, Ticket, Project, Comment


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
        """不传 created_at 时，应自动生成 ISO 8601 格式的时间"""
        t = Ticket(id=1, title="标题")
        datetime.fromisoformat(t.created_at)

    def test_wrong_enum_value_raises(self):
        """传入错误的枚举值时，应抛出 ValueError"""
        with pytest.raises(ValueError):
            Ticket(id=1, title="标题", status=Status("not_a_status"))
        with pytest.raises(ValueError):
            Ticket(id=1, title="标题", priority=Priority("not_a_priority"))


class TestToDict:
    def test_enums_serialized_to_strings(self):
        """枚举应序列化成其 value（字符串），而不是 Enum 对象"""
        t = Ticket(
            id=1,
            title="标题",
            status=Status.DONE,
            priority=Priority.HIGH,
            assignee="张三",
        )
        d = t.to_dict()
        assert d["status"] == "done"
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


class TestMagicMethod:

    def test_print_Ticket(self):
        t = Ticket(id=1, title="测试打印Ticket对象")
        print(t)

    def test_title_value_is_null(self):
        """传的title为空字符串时应抛出valueError"""
        with pytest.raises(ValueError):
            Ticket.from_dict({"id": 1, "title": ""})

    def test_ticket_is_True_or_False(self):
        """测试title的状态为OPEN、INPROGRESS、DONE时的bool返回值"""
        t1 = Ticket(id=1, title="标题", status=Status.OPEN)
        assert bool(t1) is True
        t2 = Ticket(id=1, title="标题", status=Status.IN_PROGRESS)
        assert bool(t2) is True
        t3 = Ticket(id=1, title="标题", status=Status.DONE)
        assert bool(t3) is False

    def test_hash_by_id(self):
        t1 = Ticket(id=1, title="a")
        t2 = Ticket(id=1, title="b")
        assert hash(t1) == hash(t2)
        assert len({t1, t2} ) == 2

class TestProject:
    def test_required_only(self):
        p = Project(id=1, name="project1")
        assert p.id == 1
        assert p.name == "project1"
        assert p.description == ""

    def test_missing_required_fields_or_values(self):
        with pytest.raises(ValueError):
            p = Project(id=1, name="")
        with pytest.raises(ValueError):
            p = Project.from_dict({"id":1})
        with pytest.raises(ValueError):
            p = Project.from_dict({"name": "123"})
        with pytest.raises(ValueError):
            p = Project.from_dict({"id": 1, "name": ""})

    def test_round_trip(self):
        """to_dict之后from_dict应还原出等价的对象"""
        p1 = Project(id=1, name="test name", description="test desc")
        p2 = Project.from_dict(p1.to_dict())
        assert p1 == p2

class TestComment:
    def test_created_comment(self):
        c = Comment(id=1, ticket_id=1, author="wxl", content="123")
        assert c.id == 1
        assert c.ticket_id == 1
        assert c.author == "wxl"
        assert c.content == "123"
        assert datetime.fromisoformat(c.created_at)

    def test_value_error(self):
        with pytest.raises(ValueError):
            c1 = Comment.from_dict({"id": 1, "ticket_id": 1})
        with pytest.raises(ValueError):
            c2 = Comment.from_dict({"id": 1, "author": "1"})
        with pytest.raises(ValueError):
            c3 = Comment.from_dict({"id": 1, "ticket_id": 1, "author": "www", "content": ""})
        with pytest.raises(ValueError):
            c4 = Comment.from_dict({"id": 1, "ticket_id": 1, "author": "", "content": "111"})

