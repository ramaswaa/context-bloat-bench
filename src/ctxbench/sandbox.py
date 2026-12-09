"""Code Mode sandbox: run model-written Python in a separate, isolated interpreter.

The tier's tools are exposed as plain Python functions (`support__get_ticket(ticket_id=...)`).
Intermediate payloads stay in the subprocess; only printed output (capped) returns to the model.

Isolation here: separate process, `python -I` (no site-packages, no user env), empty temp working
directory, minimal environment, wall-clock timeout, capped output. NOT enforced: network and
filesystem access, which on Linux would need a container or seccomp. That is acceptable for this
benchmark (the code only sees synthetic data) and is stated in the README; a production Code Mode
deployment needs a real sandbox.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

MAX_STDOUT_CHARS = 2000
TIMEOUT_S = 20
SRC_DIR = str(Path(__file__).resolve().parents[1])

_RUNNER = r"""
import sys, json, io, contextlib, traceback
sys.path.insert(0, SRC_DIR)
from ctxbench.tools import ALL_TOOLS, call_tool

payload = json.loads(sys.stdin.read())
calls = []

def _make(name):
    tool = ALL_TOOLS[name]
    order = sorted(tool.params, key=lambda k: not tool.params[k].get("required"))
    def fn(*args, **kwargs):
        if len(args) > len(order):
            raise TypeError(f"{name}() takes at most {len(order)} positional arguments")
        merged = dict(zip(order, args))
        merged.update({k: v for k, v in kwargs.items() if v is not None})
        calls.append(name)
        return call_tool(name, merged, set(payload["allowed"]))
    fn.__name__ = name
    fn.__doc__ = tool.description
    return fn

ns = {"__name__": "__main__"}
for _n in payload["allowed"]:
    ns[_n] = _make(_n)

buf = io.StringIO()
error = None
try:
    with contextlib.redirect_stdout(buf):
        exec(compile(payload["code"], "<agent_code>", "exec"), ns)
except BaseException:
    tb = traceback.format_exc().strip().splitlines()
    error = "\n".join(tb[-6:])
print(json.dumps({"stdout": buf.getvalue(), "error": error, "calls": calls}))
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
            parts.append(f"ERROR: execution exceeded {TIMEOUT_S}s and was stopped")
        elif self.error:
            parts.append("ERROR:\n" + self.error)
        return "\n".join(parts)


def run_code(code: str, allowed_tools: list[str]) -> ExecResult:
    runner = _RUNNER.replace("SRC_DIR", repr(SRC_DIR), 1)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}
    with tempfile.TemporaryDirectory(prefix="ctxbench-sbx-") as tmp:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", runner],
                input=json.dumps({"code": code, "allowed": allowed_tools}),
                capture_output=True, text=True, timeout=TIMEOUT_S, cwd=tmp, env=env,
            )
        except subprocess.TimeoutExpired:
            return ExecResult(stdout="", error=None, timed_out=True)
    lines = proc.stdout.strip().splitlines()
    try:
        data = json.loads(lines[-1])
    except (IndexError, json.JSONDecodeError):
        return ExecResult(stdout="", error=(proc.stderr.strip()[-800:] or "sandbox produced no result"))
    out = data["stdout"]
    truncated = len(out) > MAX_STDOUT_CHARS
    return ExecResult(stdout=out[:MAX_STDOUT_CHARS], error=data["error"], tool_calls=data["calls"],
                      truncated=truncated)
