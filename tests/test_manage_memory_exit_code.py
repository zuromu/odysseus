"""manage_memory results carry exit_code like manage_notes / manage_calendar.

The completion gate treats a tool result as authoritative only when it holds an
integer ``exit_code`` (backend/agent/evidence.py, ``record_tool_event``).  Notes
and calendar results set it; memory results did not, so a successful memory add
was never recorded as a completed operation and the reply that named it was
trimmed as an unsupported execution claim (issue #7530).
"""

import asyncio
import json

from backend.agent.evidence import EvidenceLedger
from src import ai_interaction
from src.memory import MemoryManager


def _isolated_manager(tmp_path, monkeypatch):
    manager = MemoryManager(str(tmp_path))
    monkeypatch.setattr(ai_interaction, "_memory_manager", manager)
    monkeypatch.setattr(ai_interaction, "_memory_vector", None)
    return manager


def test_successful_add_is_a_completed_operation(tmp_path, monkeypatch):
    _isolated_manager(tmp_path, monkeypatch)
    content = json.dumps(
        {"action": "add", "text": "My dog takes a heart pill at 8 AM", "category": "fact"}
    )

    result = asyncio.run(ai_interaction.do_manage_memory(content, "s1", owner="alice"))

    assert result.get("exit_code") == 0, result
    ledger = EvidenceLedger()
    ledger.record_tool_event({"tool": "manage_memory", "command": content, "round": 1, **result})
    assert ledger.completed_operations() == ("manage_memory add",)


def test_failed_add_reports_nonzero_exit_code(tmp_path, monkeypatch):
    _isolated_manager(tmp_path, monkeypatch)

    result = asyncio.run(ai_interaction.do_manage_memory("add\n"))

    assert "error" in result, result
    assert result.get("exit_code") == 1, result
    ledger = EvidenceLedger()
    ledger.record_tool_event({"tool": "manage_memory", "command": "add\n", "round": 1, **result})
    assert ledger.completed_operations() == ()
