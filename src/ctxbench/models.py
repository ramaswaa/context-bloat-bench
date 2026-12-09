"""Model backends: OpenAI-compatible streaming client, and a scripted oracle for offline tests.

The OpenAI client works against any OpenAI-compatible endpoint (`base_url`), so an open model
served by vLLM or Ollama can be benchmarked with the same harness.
"""

from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # raw JSON string as produced by the model


@dataclass
class ModelTurn:
    content: str
    tool_calls: list[ToolCall]
    prompt_tokens: int
    cached_tokens: int
    completion_tokens: int
    ttft_s: float | None
    latency_s: float


class Model(Protocol):
    name: str

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelTurn: ...


class OpenAIChatModel:
    """Streaming Chat Completions with parallel tool calls; measures TTFT and cached prompt tokens."""

    def __init__(self, model: str, base_url: str | None = None, api_key: str | None = None,
                 temperature: float | None = None, max_retries: int = 4) -> None:
        from openai import OpenAI

        self.name = model
        self.client = OpenAI(base_url=base_url, api_key=api_key, max_retries=0, timeout=120)
        self.temperature = temperature
        self.max_retries = max_retries

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelTurn:
        import openai

        delay = 2.0
        for attempt in range(self.max_retries + 1):
            try:
                return self._once(messages, tools)
            except (openai.RateLimitError, openai.APIConnectionError, openai.APITimeoutError,
                    openai.InternalServerError) as exc:
                if attempt == self.max_retries:
                    raise
                if isinstance(exc, openai.RateLimitError) and "quota" in str(exc).lower():
                    raise  # out of credits: retrying will not help
                time.sleep(delay + random.random())
                delay *= 2
        raise RuntimeError("unreachable")

    def _once(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelTurn:
        t0 = time.perf_counter()
        stream = self.client.chat.completions.create(
            model=self.name, messages=messages, tools=tools, tool_choice="auto",
            parallel_tool_calls=True, stream=True, stream_options={"include_usage": True},
            **({"temperature": self.temperature} if self.temperature is not None else {}),
        )
        ttft = None
        content: list[str] = []
        calls: dict[int, dict[str, str]] = {}
        usage = None
        for chunk in stream:
            if chunk.usage is not None:
                usage = chunk.usage
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if ttft is None and (delta.content or delta.tool_calls):
                ttft = time.perf_counter() - t0
            if delta.content:
                content.append(delta.content)
            for tc in delta.tool_calls or []:
                slot = calls.setdefault(tc.index, {"id": "", "name": "", "arguments": ""})
                if tc.id:
                    slot["id"] = tc.id
                if tc.function and tc.function.name:
                    slot["name"] += tc.function.name
                if tc.function and tc.function.arguments:
                    slot["arguments"] += tc.function.arguments
        latency = time.perf_counter() - t0
        cached = 0
        if usage is not None and getattr(usage, "prompt_tokens_details", None) is not None:
            cached = usage.prompt_tokens_details.cached_tokens or 0
        return ModelTurn(
            content="".join(content),
            tool_calls=[ToolCall(c["id"] or f"call_{i}", c["name"], c["arguments"]) for i, c in sorted(calls.items())],
            prompt_tokens=usage.prompt_tokens if usage else 0,
            cached_tokens=cached,
            completion_tokens=usage.completion_tokens if usage else 0,
            ttft_s=ttft, latency_s=latency,
        )


# --------------------------------------------------------------------------- offline oracle

_ENC = None


def count_tokens(text: str) -> int:
    global _ENC
    try:
        if _ENC is None:
            import tiktoken

            _ENC = tiktoken.get_encoding("o200k_base")
        return len(_ENC.encode(text))
    except Exception:
        return len(text) // 4


@dataclass
class ScriptedModel:
    """A perfect agent that follows the task's known plan. Tests the harness, never the results.

    Token counts are tiktoken estimates of the request (messages + tool schemas)."""

    task: Any
    arch: str
    name: str = "scripted-oracle"
    step: int = 0
    state: dict[str, Any] = field(default_factory=dict)

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelTurn:
        results = self._last_results(messages)
        calls = self._next(results)
        self.step += 1
        prompt = count_tokens(json.dumps(messages) + json.dumps(tools))
        return ModelTurn("", [ToolCall(f"c{self.step}_{i}", n, json.dumps(a)) for i, (n, a) in enumerate(calls)],
                         prompt, 0, 20 * len(calls), 0.0, 0.0)

    @staticmethod
    def _last_results(messages: list[dict[str, Any]]) -> list[Any]:
        out: list[Any] = []
        for m in reversed(messages):
            if m["role"] != "tool":
                break
            try:
                out.append(json.loads(m["content"]))
            except json.JSONDecodeError:
                out.append(m["content"])
        return list(reversed(out))

    def _next(self, res: list[Any]) -> list[tuple[str, dict[str, Any]]]:
        t, p = self.task, self.task.params
        if self.arch == "code_mode":
            return self._code(res)
        searching = self.arch == "tool_search"
        s = self.step
        if t.shape == "single":
            plan = ([[("search_tools", {"query": "get support ticket"})]] if searching else []) + [
                [("support__get_ticket", {"ticket_id": p["ticket_id"]})]]
            if s < len(plan):
                return plan[s]
            return [("submit_answer", {"answer": {"priority": res[0]["priority"]}})]
        if t.shape == "fanout":
            pre = [[("search_tools", {"query": "list customer orders"}),
                    ("search_tools", {"query": "get shipment for order"})]] if searching else []
            if s < len(pre):
                return pre[s]
            s -= len(pre)
            if s == 0:
                return [("orders__list_orders", {"customer_id": p["customer_id"], "placed_from": p["placed_from"],
                                                 "placed_to": p["placed_to"]})]
            if s == 1:
                self.state["orders"] = {o["order_id"]: o for o in res[0]["orders"]}
                return [("logistics__get_shipment", {"order_id": oid}) for oid in self.state["orders"]]
            from datetime import date

            late = [r for r in res if (date.fromisoformat(r["delivered_date"]) - date.fromisoformat(r["promised_date"])).days > 3]
            total = round(sum(self.state["orders"][r["order_id"]]["order_total"] for r in late), 2)
            return [("submit_answer", {"answer": {"late_orders": len(late), "late_total": total}})]
        # multi
        pre = [[("search_tools", {"query": q}) for q in ("get support ticket", "get customer account manager",
                                                         "get employee profile", "list customer invoices",
                                                         "list customer orders", "get product unit price")]] if searching else []
        if s < len(pre):
            return pre[s]
        s -= len(pre)
        if s == 0:
            return [("support__get_ticket", {"ticket_id": p["ticket_id"]})]
        if s == 1:
            return [("crm__get_customer", {"customer_id": res[0]["customer_id"]})]
        if s == 2:
            cid = res[0]["customer_id"]
            return [("hr__get_employee", {"employee_id": res[0]["account_manager_id"]}),
                    ("billing__list_invoices", {"customer_id": cid, "status": "overdue"}),
                    ("orders__list_orders", {"customer_id": cid})]
        if s == 3:
            emp, inv, orders = res
            self.state["am"] = emp["full_name"]
            self.state["overdue"] = round(sum(i["amount"] for i in inv["invoices"]), 2)
            latest = sorted(orders["orders"], key=lambda o: (o["placed_at"], o["order_id"]))[-1]
            return [("catalog__get_product", {"sku": l["sku"]}) for l in latest["lines"]]
        return [("submit_answer", {"answer": {"account_manager": self.state["am"], "overdue_total": self.state["overdue"],
                                              "max_unit_price": max(r["unit_price"] for r in res)}})]

    def _code(self, res: list[Any]) -> list[tuple[str, dict[str, Any]]]:
        t, p = self.task, self.task.params
        if self.step == 0:
            return [("search_tools", {"query": {"single": "support ticket", "multi": "customer account manager invoices orders",
                                                "fanout": "orders shipment"}[t.shape]})]
        if self.step == 1:
            code = {
                "single": lambda: f"import json\nprint(json.dumps({{'priority': support__get_ticket(ticket_id='{p['ticket_id']}')['priority']}}))",
                "multi": lambda: (
                    "import json\n"
                    f"t = support__get_ticket(ticket_id='{p['ticket_id']}')\n"
                    "c = crm__get_customer(customer_id=t['customer_id'])\n"
                    "am = hr__get_employee(employee_id=c['account_manager_id'])['full_name']\n"
                    "inv = billing__list_invoices(customer_id=c['customer_id'], status='overdue')['invoices']\n"
                    "orders = orders__list_orders(customer_id=c['customer_id'])['orders']\n"
                    "latest = sorted(orders, key=lambda o: (o['placed_at'], o['order_id']))[-1]\n"
                    "mx = max(catalog__get_product(sku=l['sku'])['unit_price'] for l in latest['lines'])\n"
                    "print(json.dumps({'account_manager': am, 'overdue_total': round(sum(i['amount'] for i in inv), 2), 'max_unit_price': mx}))"
                ),
                "fanout": lambda: (
                    "import json\nfrom datetime import date\n"
                    f"orders = orders__list_orders(customer_id='{p['customer_id']}', placed_from='{p['placed_from']}', placed_to='{p['placed_to']}')['orders']\n"
                    "late = []\n"
                    "for o in orders:\n"
                    "    s = logistics__get_shipment(order_id=o['order_id'])\n"
                    "    if (date.fromisoformat(s['delivered_date']) - date.fromisoformat(s['promised_date'])).days > 3:\n"
                    "        late.append(o)\n"
                    "print(json.dumps({'late_orders': len(late), 'late_total': round(sum(o['order_total'] for o in late), 2)}))"
                ),
            }[t.shape]()
            return [("execute_python", {"code": code})]
        out = res[0] if isinstance(res[0], str) else json.dumps(res[0])
        return [("submit_answer", {"answer": json.loads(out.strip().splitlines()[0])})]
