"""Code Mode sandbox: a persistent, isolated Python REPL per run.

The tier's tools are exposed as plain Python functions (`support__get_ticket(ticket_id=...)`).
Intermediate payloads stay in the subprocess; only printed output (capped) returns to the model.

REPL semantics, like a notebook or most Code Mode runtimes: variables persist across
`execute_python` calls within one run, and the value of a final bare expression is shown.
(The first pilot used a fresh interpreter per call; the model kept reusing variables and burned
its turn budget on NameErrors, which measured our sandbox choice, not Code Mode.)

Isolation: separate process, `python -I` (no site-packages, no user env), empty temp working
directory, minimal environment (no API keys), per-execution timeout (the REPL is restarted and
its state lost on timeout), capped output. NOT enforced: network and filesystem access, which
would need a container or seccomp. Stated in the README.
"""

from __future__ import annotations

import json
import os
import select
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

MAX_STDOUT_CHARS = 2000
TIMEOUT_S = 20
SRC_DIR = str(Path(__file__).resolve().parents[1])
SENTINEL = "\x1e__CTXBENCH_RESULT__"

_RUNNER = r"""
import sys, json, io, contextlib, traceback, ast
sys.path.insert(0, SRC_DIR)
from ctxbench.tools import ALL_TOOLS, call_tool

allowed = json.loads(sys.stdin.readline())
calls = []
_proto = sys.stdout

def _make(name):
    tool = ALL_TOOLS[name]
    order = sorted(tool.params, key=lambda k: not tool.params[k].get("required"))
    def fn(*args, **kwargs):
        if len(args) > len(order):
            raise TypeError(f"{name}() takes at most {len(order)} positional arguments")
        merged = dict(zip(order, args))
        merged.update({k: v for k, v in kwargs.items() if v is not None})
        calls.append(name)
        return call_tool(name, merged, set(allowed))
    fn.__name__ = name
    fn.__doc__ = tool.description
    return fn

ns = {"__name__": "__main__"}
for _n in allowed:
    ns[_n] = _make(_n)

for line in sys.stdin:
    code = json.loads(line)["code"]
    calls.clear()
    buf = io.StringIO()
    error = None
    try:
        with contextlib.redirect_stdout(buf):
            tree = ast.parse(code, "<agent_code>")
            last = tree.body[-1] if tree.body and isinstance(tree.body[-1], ast.Expr) else None
            if last is not None:
                tree.body = tree.body[:-1]
            exec(compile(tree, "<agent_code>", "exec"), ns)
            if last is not None:
                value = eval(compile(ast.Expression(last.value), "<agent_code>", "eval"), ns)
                if value is not None:
                    print(repr(value))
    except BaseException:
        tb = traceback.format_exc().strip().splitlines()
        error = "\n".join(l for l in tb[-6:] if "exec(compile" not in l and "eval(compile" not in l and "~~~" not in l)
    _proto.write(SENTINEL + json.dumps({"stdout": buf.getvalue(), "error": error, "calls": list(calls)}) + "\n")
    _proto.flush()
"""


@dataclass
class ExecResult:
    stdout: str
    error: str | None
    tool_calls: list[str] = field(default_factory=list)
    truncated: bool = False
    timed_out: bool = False

    def for_model(self) -> str:
        parts = []
        out = self.stdout
        if self.truncated:
            out += f"\n[stdout truncated to {MAX_STDOUT_CHARS} characters]"
        parts.append(out if out else "(no output: print what you need)")
        if self.timed_out:
            parts.append(f"ERROR: execution exceeded {TIMEOUT_S}s and was stopped; the session was restarted and variables were lost")
        elif self.error:
            parts.append("ERROR:\n" + self.error)
        return "\n".join(parts)


class Sandbox:
    """One persistent REPL subprocess. Use as a context manager or call close()."""

    def __init__(self, allowed_tools: list[str]) -> None:
        self.allowed = allowed_tools
        self.proc: subprocess.Popen[str] | None = None
        self._tmp: tempfile.TemporaryDirectory[str] | None = None

    def _start(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="ctxbench-sbx-")
        runner = _RUNNER.replace("SRC_DIR", repr(SRC_DIR), 1).replace("SENTINEL", repr(SENTINEL), 1)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONHASHSEED": "0",
               "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"}
        self.proc = subprocess.Popen(
            [sys.executable, "-I", "-c", runner], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, cwd=self._tmp.name, env=env, bufsize=1,
        )
        assert self.proc.stdin
        self.proc.stdin.write(json.dumps(self.allowed) + "\n")
        self.proc.stdin.flush()

    def run(self, code: str) -> ExecResult:
        if self.proc is None or self.proc.poll() is not None:
            self.close()
            self._start()
        assert self.proc and self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(json.dumps({"code": code}) + "\n")
        self.proc.stdin.flush()
        deadline = time.monotonic() + TIMEOUT_S
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self.close()  # state is lost; the next run starts a fresh REPL
                return ExecResult(stdout="", error=None, timed_out=True)
            ready, _, _ = select.select([self.proc.stdout], [], [], remaining)
            if not ready:
                continue
            line = self.proc.stdout.readline()
            if not line:  # process died
                err = (self.proc.stderr.read() if self.proc.stderr else "")[-800:]
                self.close()
                return ExecResult(stdout="", error=err.strip() or "sandbox process exited")
            if line.startswith(SENTINEL):
                data = json.loads(line[len(SENTINEL):])
                out = data["stdout"]
                return ExecResult(stdout=out[:MAX_STDOUT_CHARS], error=data["error"], tool_calls=data["calls"],
                                  truncated=len(out) > MAX_STDOUT_CHARS)
            # anything else on the protocol stream (e.g. os.write to fd 1) is ignored

    def close(self) -> None:
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.wait()
            for s in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                if s:
                    s.close()
            self.proc = None
        if self._tmp is not None:
            self._tmp.cleanup()
            self._tmp = None

    def __enter__(self) -> "Sandbox":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def run_code(code: str, allowed_tools: list[str]) -> ExecResult:
    """One-shot helper (fresh REPL)."""
    with Sandbox(allowed_tools) as sb:
        return sb.run(code)
