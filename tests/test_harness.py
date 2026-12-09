from __future__ import annotations

import json
from pathlib import Path

import pytest

from ctxbench.arch import ARCHS, BM25, make_arch
from ctxbench.models import ModelTurn, ScriptedModel, ToolCall
from ctxbench.report import cells, crossovers, wilson
from ctxbench.runner import run_one, sweep
from ctxbench.sandbox import MAX_STDOUT_CHARS, run_code
from ctxbench.tools import CONFUSERS, CORE, TIERS, call_tool, catalogue
from ctxbench.workloads import all_tasks, grade


def test_tiers_nest_and_spread_confusers() -> None:
    sizes = {n: sum(t.kind == "confuser" for t in catalogue(n)) for n in TIERS}
    assert sizes == {8: 0, 16: 2, 32: 4, 64: 6, 120: 8}
    for a, b in zip(TIERS, TIERS[1:]):
        assert [t.name for t in catalogue(a)] == [t.name for t in catalogue(b)][:a]
    assert len({t.name for t in catalogue(120)}) == 120


def test_tool_argument_validation() -> None:
    assert "error" in call_tool("support__get_ticket", {})
    assert "error" in call_tool("support__get_ticket", {"ticket_id": "TK-5001", "x": 1})
    assert "error" in call_tool("support__get_ticket", {"ticket_id": "TK-5001"}, allowed={"crm__get_customer"})
    assert call_tool("support__get_ticket", {"ticket_id": "TK-5001"})["ticket_id"] == "TK-5001"


def test_single_tasks_are_not_guessable() -> None:
    pri = [t.expected["priority"] for t in all_tasks() if t.shape == "single"]
    assert len(set(pri)) == len(pri)


@pytest.mark.parametrize("query, tool", [("get support ticket", "support__get_ticket"),
                                         ("list customer orders", "orders__list_orders"),
                                         ("get shipment for order", "logistics__get_shipment")])
def test_bm25_finds_core_tools_in_largest_tier(query: str, tool: str) -> None:
    assert tool in [t.name for t in BM25(catalogue(120)).search(query)]


def test_grading_tolerates_format_not_values() -> None:
    t = next(t for t in all_tasks() if t.shape == "multi")
    ok = {k: (f"${v:,.2f}" if isinstance(v, float) else v.upper()) for k, v in t.expected.items()}
    assert grade(t, ok)[0]
    bad = dict(t.expected, overdue_total=t.expected["overdue_total"] + 1)
    assert not grade(t, bad)[0]
    assert not grade(t, "not a dict")[0]


def test_sandbox_counts_calls_caps_output_and_times_out(monkeypatch: pytest.MonkeyPatch) -> None:
    r = run_code("for i in range(3): support__get_ticket('TK-5001')\nprint('x'*5000)", ["support__get_ticket"])
    assert r.tool_calls == ["support__get_ticket"] * 3 and r.truncated and len(r.stdout) == MAX_STDOUT_CHARS
    r = run_code("crm__get_customer(customer_id='C-1001')", ["support__get_ticket"])
    assert r.error and "NameError" in r.error  # tools outside the tier are not defined
    r = run_code("1/0", [])
    assert "ZeroDivisionError" in r.error
    import ctxbench.sandbox as sb

    monkeypatch.setattr(sb, "TIMEOUT_S", 1)
    assert run_code("while True: pass", []).timed_out


def test_sandbox_has_no_inherited_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-leak")
    r = run_code("import os; print(os.environ.get('OPENAI_API_KEY'))", [])
    assert r.stdout.strip() == "None"


def test_tool_search_only_exposes_loaded_tools() -> None:
    a = make_arch("tool_search", catalogue(32))
    assert [t["function"]["name"] for t in a.tools()] == ["search_tools", "submit_answer"]
    assert a.handle("support__get_ticket", {"ticket_id": "TK-5001"}).tool_error
    a.handle("search_tools", {"query": "get support ticket"})
    assert "support__get_ticket" in [t["function"]["name"] for t in a.tools()]
    assert not a.handle("support__get_ticket", {"ticket_id": "TK-5001"}).tool_error


@pytest.mark.parametrize("arch", ARCHS)
def test_oracle_solves_every_task(arch: str) -> None:
    for t in all_tasks():
        r = run_one(t, arch, 32, ScriptedModel(t, arch))
        assert r.correct, (t.task_id, r.failure, r.error, r.answer)


class _Confused:
    """Calls the account-owner confuser instead of the account manager, then submits its answer."""

    name = "confused"

    def __init__(self) -> None:
        self.step = 0

    def complete(self, messages, tools):
        self.step += 1
        if self.step == 1:
            calls = [ToolCall("a", "crm__get_account_owner", json.dumps({"customer_id": "C-1001"}))]
        else:
            calls = [ToolCall("b", "submit_answer", json.dumps({"answer": {"account_manager": "Nobody"}}))]
        return ModelTurn("", calls, 100, 0, 10, 0.1, 0.2)


def test_failure_taxonomy_flags_confuser_use() -> None:
    t = next(t for t in all_tasks() if t.shape == "multi")
    r = run_one(t, "eager", 120, _Confused())
    assert not r.correct and r.failure == "wrong_tool" and r.confuser_calls == 1


class _Silent:
    name = "silent"

    def complete(self, messages, tools):
        return ModelTurn("I think it is high.", [], 50, 0, 5, 0.1, 0.1)


def test_no_tool_call_is_nudged_then_no_answer() -> None:
    t = all_tasks()[0]
    r = run_one(t, "eager", 8, _Silent())
    assert r.failure == "no_answer" and r.nudges == 2 and r.model_calls == 3


class _Boom:
    name = "boom"

    def complete(self, messages, tools):
        raise RuntimeError("API down")


def test_sweep_resumes_and_retries_infra_errors(tmp_path: Path) -> None:
    tasks = all_tasks()[:2]
    out = tmp_path / "runs.jsonl"
    sweep(tasks, ["eager"], [8], 1, lambda t, a: _Boom(), "m", out, workers=1, log=lambda s: None)
    assert all(json.loads(l)["failure"] == "infra_error" for l in out.read_text().splitlines())
    sweep(tasks, ["eager"], [8], 1, lambda t, a: ScriptedModel(t, a, name="m"), "m", out, workers=1, log=lambda s: None)
    rows = [json.loads(l) for l in out.read_text().splitlines()]
    assert sum(r["correct"] for r in rows) == 2  # infra errors re-run on resume
    n = len(rows)
    sweep(tasks, ["eager"], [8], 1, lambda t, a: ScriptedModel(t, a, name="m"), "m", out, workers=1, log=lambda s: None)
    assert len(out.read_text().splitlines()) == n  # nothing re-run once done


def _row(arch: str, tier: int, prompt: int) -> dict:
    return {"model": "gpt-4.1-mini", "arch": arch, "tier": tier, "shape": "fanout", "correct": True,
            "failure": None, "prompt_tokens": prompt, "cached_tokens": 0, "completion_tokens": 100,
            "peak_prompt_tokens": prompt, "model_calls": 2, "tool_calls": 1, "wall_s": 1.0, "turns": []}


def test_crossover_needs_a_reliable_and_lasting_win() -> None:
    rows = []
    for tier, eager, alt in [(8, 1000, 3000), (16, 2000, 1950), (32, 4000, 1500), (64, 8000, 1500)]:
        rows += [_row("eager", tier, eager + d) for d in (-50, 0, 50)]
        rows += [_row("code_mode", tier, alt + d) for d in (-50, 0, 50)]
    x = next(c for c in crossovers(cells(rows)) if c["alt"] == "code_mode")
    assert x["crossover_tier"] == 32  # at 16 the gap is inside the noise


def test_wilson_interval() -> None:
    lo, hi = wilson(4, 4)
    assert round(lo, 2) == 0.51 and hi == 1.0


def test_sandbox_persists_state_and_echoes_last_expression() -> None:
    from ctxbench.sandbox import Sandbox

    with Sandbox(["support__get_ticket"]) as sb:
        r1 = sb.run("t = support__get_ticket('TK-5001')")
        assert r1.error is None and r1.stdout == "" and r1.tool_calls == ["support__get_ticket"]
        r2 = sb.run("t['ticket_id']")
        assert r2.stdout.strip() == "'TK-5001'" and r2.tool_calls == []
        r3 = sb.run("x = 1\nx + 1")
        assert r3.stdout.strip() == "2"


def test_sandbox_timeout_restarts_with_fresh_state(monkeypatch: pytest.MonkeyPatch) -> None:
    import ctxbench.sandbox as sbm

    monkeypatch.setattr(sbm, "TIMEOUT_S", 1)
    with sbm.Sandbox([]) as sb:
        sb.run("a = 5")
        assert sb.run("while True: pass").timed_out
        assert "NameError" in sb.run("a").error


def test_tool_search_k_env_only_affects_tool_search(monkeypatch):
    from ctxbench.arch import make_arch, tool_search_k, SEARCH_TOP_K
    from ctxbench.tools import catalogue
    assert tool_search_k() == SEARCH_TOP_K
    monkeypatch.setenv("CTXBENCH_SEARCH_K", "10")
    assert tool_search_k() == 10
    ts = make_arch("tool_search", catalogue(120))
    ts.handle("search_tools", {"query": "customer account manager employee"})
    assert len(ts.loaded) > SEARCH_TOP_K


def test_retrieval_text_is_opt_in(monkeypatch):
    from ctxbench.arch import BM25
    from ctxbench.tools import catalogue, ALL_TOOLS
    q = "support ticket TK-5089 customer account manager overdue invoices recent order"
    assert "Use for:" not in ALL_TOOLS["hr__get_employee"].full_description
    assert "hr__get_employee" not in [t.name for t in BM25(catalogue(120)).search(q, 5)]
    monkeypatch.setenv("CTXBENCH_TOOL_TEXT", "retrieval")
    assert "Use for:" in ALL_TOOLS["hr__get_employee"].full_description
    assert "hr__get_employee" in [t.name for t in BM25(catalogue(120)).search(q, 5)]
    assert "Use for:" not in ALL_TOOLS["crm__get_account_owner"].full_description
