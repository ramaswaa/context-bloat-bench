"""Agent loop, per-run telemetry, failure taxonomy, and a resumable sweep."""

from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from ctxbench.arch import make_arch
from ctxbench.models import Model
from ctxbench.tools import ALL_TOOLS, catalogue
from ctxbench.workloads import Task, grade

MAX_TURNS = 16
MAX_NUDGES = 2
NUDGE = "You have not submitted an answer. Continue with tools, then call submit_answer."

# Failure taxonomy, first match wins.
FAILURES = ("infra_error", "no_answer", "wrong_tool", "sandbox_error", "tool_error", "wrong_answer")


@dataclass
class TurnTrace:
    prompt_tokens: int
    cached_tokens: int
    completion_tokens: int
    ttft_s: float | None
    latency_s: float
    tools_offered: int
    calls: list[str]
    executed: list[str]


@dataclass
class RunRecord:
    key: str
    task_id: str
    shape: str
    arch: str
    tier: int
    model: str
    repeat: int
    correct: bool = False
    per_key: dict[str, bool] = field(default_factory=dict)
    answer: Any = None
    expected: Any = None
    failure: str | None = None
    error: str | None = None
    model_calls: int = 0
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    peak_prompt_tokens: int = 0
    tool_calls: int = 0
    confuser_calls: int = 0
    tool_errors: int = 0
    sandbox_errors: int = 0
    nudges: int = 0
    wall_s: float = 0.0
    turns: list[TurnTrace] = field(default_factory=list)
    transcript: list[dict[str, Any]] | None = None


def run_key(task_id: str, arch: str, tier: int, model: str, repeat: int) -> str:
    return f"{model}|{arch}|{tier}|{task_id}|{repeat}"


def _parse_args(raw: str) -> dict[str, Any] | None:
    try:
        v = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return None
    return v if isinstance(v, dict) else None


def run_one(task: Task, arch_name: str, tier: int, model: Model, repeat: int = 0,
            save_transcript: bool = False) -> RunRecord:
    arch = make_arch(arch_name, catalogue(tier))
    rec = RunRecord(run_key(task.task_id, arch_name, tier, model.name, repeat), task.task_id, task.shape,
                    arch_name, tier, model.name, repeat, expected=task.expected)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": arch.system_prompt()},
        {"role": "user", "content": task.prompt},
    ]
    t0 = time.perf_counter()
    submitted = False
    try:
        while rec.model_calls < MAX_TURNS and not submitted:
            tools = arch.tools()
            turn = model.complete(messages, tools)
            rec.model_calls += 1
            rec.prompt_tokens += turn.prompt_tokens
            rec.cached_tokens += turn.cached_tokens
            rec.completion_tokens += turn.completion_tokens
            rec.peak_prompt_tokens = max(rec.peak_prompt_tokens, turn.prompt_tokens)
            trace = TurnTrace(turn.prompt_tokens, turn.cached_tokens, turn.completion_tokens, turn.ttft_s,
                              turn.latency_s, len(tools), [c.name for c in turn.tool_calls], [])
            rec.turns.append(trace)

            assistant: dict[str, Any] = {"role": "assistant", "content": turn.content or None}
            if turn.tool_calls:
                assistant["tool_calls"] = [{"id": c.id, "type": "function",
                                            "function": {"name": c.name, "arguments": c.arguments}}
                                           for c in turn.tool_calls]
            messages.append(assistant)

            if not turn.tool_calls:
                if rec.nudges >= MAX_NUDGES:
                    break
                rec.nudges += 1
                messages.append({"role": "user", "content": NUDGE})
                continue

            for call in turn.tool_calls:
                args = _parse_args(call.arguments)
                if call.name == "submit_answer" and not submitted:
                    submitted = True
                    rec.answer = (args or {}).get("answer", args)
                    content = "submitted"
                elif call.name == "submit_answer":
                    content = "already submitted"
                elif args is None:
                    rec.tool_errors += 1
                    content = json.dumps({"error": "arguments were not a JSON object"})
                else:
                    step = arch.handle(call.name, args)
                    content = step.content
                    trace.executed.extend(step.executed)
                    rec.tool_calls += len(step.executed)
                    rec.confuser_calls += sum(ALL_TOOLS[n].kind == "confuser" for n in step.executed if n in ALL_TOOLS)
                    rec.tool_errors += step.tool_error
                    rec.sandbox_errors += step.sandbox_error
                messages.append({"role": "tool", "tool_call_id": call.id, "content": content})
    except Exception as exc:  # API failure: recorded, never silently dropped
        rec.error = f"{type(exc).__name__}: {str(exc)[:300]}"
    finally:
        arch.close()
    rec.wall_s = round(time.perf_counter() - t0, 3)
    if save_transcript:
        rec.transcript = [_clip(m) for m in messages]

    if submitted:
        rec.correct, rec.per_key = grade(task, rec.answer)
    rec.failure = None if rec.correct else _classify(rec, submitted)
    return rec


TRANSCRIPT_CLIP = 3000


def _clip(m: dict[str, Any]) -> dict[str, Any]:
    out = dict(m)
    if isinstance(out.get("content"), str) and len(out["content"]) > TRANSCRIPT_CLIP:
        out["content"] = out["content"][:TRANSCRIPT_CLIP] + f"... [{len(m['content']) - TRANSCRIPT_CLIP} chars clipped]"
    return out


def _classify(rec: RunRecord, submitted: bool) -> str:
    if rec.error:
        return "infra_error"
    if not submitted:
        return "no_answer"
    if rec.confuser_calls:
        return "wrong_tool"
    if rec.sandbox_errors:
        return "sandbox_error"
    if rec.tool_errors:
        return "tool_error"
    return "wrong_answer"


def load_done(path: Path) -> dict[str, dict[str, Any]]:
    done: dict[str, dict[str, Any]] = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("failure") != "infra_error":  # infra failures are retried on resume
                    done[r["key"]] = r
    return done


def sweep(
    tasks: list[Task], archs: list[str], tiers: list[int], repeats: int,
    model_factory: Callable[[Task, str], Model], model_name: str, out: Path,
    workers: int = 4, max_prompt_tokens: int | None = None, log: Callable[[str], None] = print,
    save_transcripts: bool = False,
) -> list[dict[str, Any]]:
    """Run every (task, arch, tier, repeat) not already in `out`; append JSONL as runs finish."""
    out.parent.mkdir(parents=True, exist_ok=True)
    done = load_done(out)
    jobs = [(t, a, n, r) for r in range(repeats) for n in tiers for a in archs for t in tasks
            if run_key(t.task_id, a, n, model_name, r) not in done]
    log(f"{len(done)} runs already done, {len(jobs)} to run")
    lock = threading.Lock()
    spent = sum(d.get("prompt_tokens", 0) for d in done.values())
    stop = threading.Event()

    def work(job: tuple[Task, str, int, int]) -> RunRecord | None:
        if stop.is_set():
            return None
        t, a, n, r = job
        return run_one(t, a, n, model_factory(t, a), r, save_transcripts)

    results = list(done.values())
    with ThreadPoolExecutor(max_workers=workers) as pool, out.open("a") as fh:
        futures = [pool.submit(work, j) for j in jobs]
        for i, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            if rec is None:
                continue
            d = asdict(rec)
            with lock:
                fh.write(json.dumps(d) + "\n")
                fh.flush()
                results.append(d)
                spent += rec.prompt_tokens
                if max_prompt_tokens and spent >= max_prompt_tokens and not stop.is_set():
                    stop.set()
                    log(f"prompt-token cap {max_prompt_tokens:,} reached; stopping after in-flight runs")
            if rec.failure == "infra_error" and "quota" in (rec.error or "").lower():
                stop.set()
                log(f"stopping: {rec.error}")
            if i % 10 == 0 or i == len(futures):
                log(f"[{i}/{len(futures)}] {rec.arch} tier={rec.tier} {rec.task_id} "
                    f"{'OK' if rec.correct else rec.failure} prompt_tokens={rec.prompt_tokens}")
    return results
