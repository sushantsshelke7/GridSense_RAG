"""LLM interface. Swap FakeLLM for a real provider later without touching anything else."""
import re
from typing import Protocol

REFUSAL = "I cannot find this in the provided documents."


class LLM(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class FakeLLM:
    """Test double: returns the first passage verbatim with a citation. No intelligence."""

    def complete(self, system: str, user: str) -> str:
        m = re.search(r"\[1\] [^\n]*\n([^\n]+)", user)
        return f"{m.group(1)} [1]" if m else REFUSAL