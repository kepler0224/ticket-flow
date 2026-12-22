from abc import ABC, abstractmethod
from .models import Ticket, Status, Priority
from collections.abc import Iterator


class Storage(ABC):

    @abstractmethod
    def load_all(self) -> list[Ticket]:
        pass

    @abstractmethod
    def iter_tickets(self) -> Iterator[Ticket]:
        pass

    @abstractmethod
    def add(self, title: str, priority: Priority = Priority.MEDIUM, creator: str = "",
            assignee: str = "") -> Ticket:
        pass

    @abstractmethod
    def get(self, ticket_id: int) -> Ticket:
        pass


    @abstractmethod
    def delete(self, ticket_id: int) -> None:
        pass

    @abstractmethod
    def update_status(self, ticket_id: int, new_status: Status) -> Ticket:
        pass