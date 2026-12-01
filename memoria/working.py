"""Memoria de trabajo: últimos N mensajes completos."""
from collections import deque
from dataclasses import dataclass


@dataclass
class Mensaje:
    role: str  # "user" | "assistant" | "system"
    content: str


class WorkingMemory:
    """Buffer FIFO de los últimos N mensajes completos (sin resumir)."""

    def __init__(self, max_messages: int = 10):
        if max_messages <= 0:
            raise ValueError("max_messages debe ser > 0")
        self.max_messages = max_messages
        self._buf: deque[Mensaje] = deque(maxlen=max_messages)

    def add(self, role: str, content: str) -> Mensaje:
        m = Mensaje(role=role, content=content)
        self._buf.append(m)
        return m

    def get_last(self, n: int | None = None) -> list[Mensaje]:
        msgs = list(self._buf)
        if n is not None:
            return msgs[-n:]
        return msgs

    def __len__(self) -> int:
        return len(self._buf)

    def clear(self) -> None:
        self._buf.clear()
