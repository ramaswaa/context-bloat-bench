"""The three context strategies, behind one interface.

- eager:       every tool schema in every request; raw JSON results appended to history.
- tool_search: only `search_tools` + `submit_answer` at start; a search loads the top-k matching
               schemas into the tools list for later turns (client-side, like `defer_loading`).
- code_mode:   `search_tools` returns Python signatures; `execute_python` runs code in a sandbox
               where every tool is a function, so loops and payloads stay out of the context.
"""

from __future__ import annotations

import json
import math
import re
import os
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from ctxbench.sandbox import Sandbox
from ctxbench.tools import Tool, call_tool, retrieval_hint

ARCHS = ("eager", "tool_search", "code_mode")
SEARCH_TOP_K = 5


def tool_search_k() -> int:
    """Top-k for the Tool Search arm only (sensitivity runs set CTXBENCH_SEARCH_K); Code Mode keeps SEARCH_TOP_K."""
    return int(os.environ.get("CTXBENCH_SEARCH_K", SEARCH_TOP_K))

SUBMIT = {"type": "function", "function": {
    "name": "submit_answer",
    "description": "Submit the final answer as a JSON object with exactly the keys the task asks for. Ends the task.",
    "parameters": {"type": "object", "properties": {"answer": {"type": "object", "description": "Final answer"}},
                   "required": ["answer"]},
}}

BASE_PROMPT = (
    "You are an operations agent with access to company systems through tools. "
    "Answer the user's question using tool results only; never guess values. "
    "Finish by calling submit_answer exactly once."
)
PROMPTS = {
    "eager": BASE_PROMPT,
    "tool_search": BASE_PROMPT + " Only a search tool is loaded at first: call search_tools to find and "
                                 "load the tools you need, then call them.",
    "code_mode": BASE_PROMPT + " Use search_tools to find tool functions, then call them from Python with "
                               "execute_python. Inside the code every tool is a Python function that returns a "
                               "dict; loop and filter in code and print only what you need. Variables persist across "
                               "execute_python calls, and the value of a final expression is shown, as in a notebook.",
}


def _tok(text: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", text.lower()) if t]


class BM25:
    def __init__(self, tools: list[Tool], k1: float = 1.2, b: float = 0.75) -> None:
        self.tools = tools
        self.docs = [_tok(t.name.replace("__", " ") + " " + t.description + " " + retrieval_hint(t.name) + " " + " ".join(t.params))
                     for t in tools]
        # Index the description only (not the return fields), so search behaves as before.
        self.avg = sum(map(len, self.docs)) / max(1, len(self.docs))
        df: Counter[str] = Counter()
        for d in self.docs:
            df.update(set(d))
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
        self.k1, self.b = k1, b

    def search(self, query: str, k: int = SEARCH_TOP_K) -> list[Tool]:
        q = _tok(query)
        scores = []
        for i, d in enumerate(self.docs):
            tf = Counter(d)
            s = sum(self.idf.get(w, 0) * tf[w] * (self.k1 + 1)
                    / (tf[w] + self.k1 * (1 - self.b + self.b * len(d) / self.avg)) for w in q if w in tf)
            scores.append((s, i))
        scores.sort(key=lambda x: (-x[0], x[1]))
        return [self.tools[i] for s, i in scores[:k] if s > 0]


@dataclass
class StepResult:
    content: str
    executed: list[str] = field(default_factory=list)  # tool names actually run (incl. inside the sandbox)
    tool_error: bool = False
    sandbox_error: bool = False


class Architecture:
    name = ""

    def __init__(self, catalogue: list[Tool]) -> None:
        self.catalogue = catalogue
        self.allowed = {t.name for t in catalogue}

    def system_prompt(self) -> str:
        return PROMPTS[self.name]

    def tools(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    def handle(self, name: str, args: dict[str, Any]) -> StepResult:
        raise NotImplementedError

    def close(self) -> None:
        pass


def _dump(x: Any) -> str:
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


class Eager(Architecture):
    name = "eager"

    def tools(self) -> list[dict[str, Any]]:
        return [t.openai_schema() for t in self.catalogue] + [SUBMIT]

    def handle(self, name: str, args: dict[str, Any]) -> StepResult:
        res = call_tool(name, args, self.allowed)
        return StepResult(_dump(res), [name] if name in self.allowed else [],
                          tool_error=isinstance(res, dict) and "error" in res)


SEARCH_SCHEMA = {"type": "function", "function": {
    "name": "search_tools",
    "description": "Search the tool catalogue by keywords. Returns the best matching tools.",
    "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "What you need to do"}},
                   "required": ["query"]},
}}


class ToolSearch(Architecture):
    name = "tool_search"

    def __init__(self, catalogue: list[Tool]) -> None:
        super().__init__(catalogue)
        self.index = BM25(catalogue)
        self.loaded: list[Tool] = []

    def tools(self) -> list[dict[str, Any]]:
        return [SEARCH_SCHEMA] + [t.openai_schema() for t in self.loaded] + [SUBMIT]

    def handle(self, name: str, args: dict[str, Any]) -> StepResult:
        if name == "search_tools":
            hits = self.index.search(str(args.get("query", "")), k=tool_search_k())
            for t in hits:
                if t not in self.loaded:
                    self.loaded.append(t)
            return StepResult(_dump({"loaded_tools": [{"name": t.name, "description": t.full_description} for t in hits]}))
        if name not in {t.name for t in self.loaded}:
            return StepResult(_dump({"error": f"tool '{name}' is not loaded; find it with search_tools"}), tool_error=True)
        res = call_tool(name, args, self.allowed)
        return StepResult(_dump(res), [name], tool_error=isinstance(res, dict) and "error" in res)


EXEC_SCHEMA = {"type": "function", "function": {
    "name": "execute_python",
    "description": "Run Python code in a persistent session. Tool functions are predefined globals. Returns printed output (capped), the value of a final expression, and errors.",
    "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "Python source"}},
                   "required": ["code"]},
}}
CODE_SEARCH_SCHEMA = {"type": "function", "function": {
    "name": "search_tools",
    "description": "Search the tool catalogue by keywords. Returns Python signatures of the best matching tool functions.",
    "parameters": SEARCH_SCHEMA["function"]["parameters"],
}}


class CodeMode(Architecture):
    name = "code_mode"

    def __init__(self, catalogue: list[Tool]) -> None:
        super().__init__(catalogue)
        self.index = BM25(catalogue)
        self.sandbox = Sandbox(sorted(self.allowed))

    def close(self) -> None:
        self.sandbox.close()

    def tools(self) -> list[dict[str, Any]]:
        return [CODE_SEARCH_SCHEMA, EXEC_SCHEMA, SUBMIT]

    def handle(self, name: str, args: dict[str, Any]) -> StepResult:
        if name == "search_tools":
            hits = self.index.search(str(args.get("query", "")))
            return StepResult("\n\n".join(t.python_stub() for t in hits) or "no matching tools")
        if name == "execute_python":
            r = self.sandbox.run(str(args.get("code", "")))
            return StepResult(r.for_model(), r.tool_calls, sandbox_error=bool(r.error or r.timed_out))
        return StepResult(_dump({"error": f"unknown tool '{name}'; call tools from execute_python"}), tool_error=True)


def make_arch(name: str, catalogue: list[Tool]) -> Architecture:
    return {"eager": Eager, "tool_search": ToolSearch, "code_mode": CodeMode}[name](catalogue)
