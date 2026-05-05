from collections import defaultdict
from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


class InMemoryChatHistory:
    """Small history store that can later be swapped for Redis or Postgres."""

    def __init__(self, max_messages: int = 12) -> None:
        self._max_messages = max_messages
        self._messages: dict[str, list[ChatMessage]] = defaultdict(list)
        self._lock = Lock()

    def get_history(self, user_id: str) -> list[ChatMessage]:
        with self._lock:
            return list(self._messages[user_id])

    def add_exchange(self, user_id: str, user_message: str, assistant_answer: str) -> None:
        with self._lock:
            self._messages[user_id].extend(
                [
                    ChatMessage(role="user", content=user_message),
                    ChatMessage(role="assistant", content=assistant_answer),
                ]
            )
            if len(self._messages[user_id]) > self._max_messages:
                self._messages[user_id] = self._messages[user_id][-self._max_messages :]
