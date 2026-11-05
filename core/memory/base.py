"""Storage contract; namespaces are routing boundaries, not authentication."""
from dataclasses import dataclass
from typing import Any, Protocol

@dataclass(frozen=True)
class Memory:
    namespace: str
    key: str
    value: Any
    updated_at: str

class MemoryStore(Protocol):
    def put(self, namespace: str, key: str, value: Any) -> Memory: ...
    def get(self, namespace: str, key: str) -> Memory | None: ...
    def list(self, namespace: str, *, limit: int = 100, offset: int = 0) -> list[Memory]: ...
    def delete(self, namespace: str, key: str) -> bool: ...
    def close(self) -> None: ...
