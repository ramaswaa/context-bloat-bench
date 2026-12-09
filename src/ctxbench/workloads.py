"""Task shapes with ground truth computed from the synthetic world.

- single: one lookup (exposes the discovery tax of Tool Search and the sandbox overhead of Code Mode)
- multi:  5-8 dependent calls (schema carry-over and round-trip accumulation)
- fanout: one call per item over ~25-40 items (O(N) tool loop vs one sandboxed loop)

The model ends every run by calling `submit_answer` with the keys the task names.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

from ctxbench.world import build_world

SHAPES = ("single", "multi", "fanout")
LATE_DAYS = 3


@dataclass(frozen=True)
class Task:
    task_id: str
    shape: str
    prompt: str
    expected: dict[str, Any]
    needed_tools: tuple[str, ...]
    params: dict[str, Any] = field(default_factory=dict)


def _late(order_id: str) -> bool:
    s = build_world().shipments[order_id]
    from datetime import date

    return (date.fromisoformat(s["delivered_date"]) - date.fromisoformat(s["promised_date"])).days > LATE_DAYS


def single_tasks(n: int = 4) -> list[Task]:
    w = build_world()
    rng = random.Random(11)
    out = []
    # One ticket per priority level, so a constant guess scores at most 1 in 4.
    by_pri = {p: sorted(t for t in w.tickets if w.tickets[t]["priority"] == p) for p in
              ("low", "medium", "high", "urgent")}
    picks = [rng.choice(by_pri[p]) for p in list(by_pri)[:n]]
    for tid in picks:
        out.append(Task(
            task_id=f"single-{tid}", shape="single",
            prompt=(f"What is the priority of support ticket {tid}? "
                    'Submit {"priority": "<low|medium|high|urgent>"}.'),
            expected={"priority": w.tickets[tid]["priority"]},
            needed_tools=("support__get_ticket",), params={"ticket_id": tid},
        ))
    return out


def multi_tasks(n: int = 4) -> list[Task]:
    w = build_world()
    rng = random.Random(12)
    out = []
    candidates = []
    for tid in sorted(w.tickets):
        cid = w.tickets[tid]["customer_id"]
        if w.customers[cid]["tier"] == "platinum":
            continue  # keep order lists short here; fan-out covers the big accounts
        if not any(i["customer_id"] == cid and i["status"] == "overdue" for i in w.invoices.values()):
            continue
        candidates.append(tid)
    for tid in rng.sample(candidates, n):
        cid = w.tickets[tid]["customer_id"]
        cust = w.customers[cid]
        am = w.employees[cust["account_manager_id"]]["full_name"]
        overdue = round(sum(i["amount"] for i in w.invoices.values()
                            if i["customer_id"] == cid and i["status"] == "overdue"), 2)
        orders = sorted((o for o in w.orders.values() if o["customer_id"] == cid),
                        key=lambda o: (o["placed_at"], o["order_id"]))
        latest = orders[-1]
        max_price = max(w.products[l["sku"]]["unit_price"] for l in latest["lines"])
        out.append(Task(
            task_id=f"multi-{tid}", shape="multi",
            prompt=(f"Support ticket {tid} was raised by a customer. Find (1) the full name of that "
                    "customer's account manager, (2) the total amount of the customer's overdue invoices, and "
                    "(3) the highest product unit price among the lines of the customer's most recent order. "
                    'Submit {"account_manager": "<full name>", "overdue_total": <number>, "max_unit_price": <number>}.'),
            expected={"account_manager": am, "overdue_total": overdue, "max_unit_price": max_price},
            needed_tools=("support__get_ticket", "crm__get_customer", "hr__get_employee",
                          "billing__list_invoices", "orders__list_orders", "catalog__get_product"),
            params={"ticket_id": tid, "customer_id": cid, "latest_order": latest["order_id"]},
        ))
    return out


FANOUT_WINDOWS = [("2026-02-01", "2026-03-15"), ("2026-04-01", "2026-05-31"),
                  ("2026-06-01", "2026-07-20"), ("2026-09-01", "2026-10-31")]


def fanout_tasks(n: int = 4) -> list[Task]:
    w = build_world()
    heavy = [c for c in sorted(w.customers) if w.customers[c]["tier"] == "platinum"]
    out = []
    for k in range(n):
        cid = heavy[k % len(heavy)]
        lo, hi = FANOUT_WINDOWS[k % len(FANOUT_WINDOWS)]
        orders = [o for o in w.orders.values() if o["customer_id"] == cid and lo <= o["placed_at"] <= hi]
        late = [o for o in orders if _late(o["order_id"])]
        out.append(Task(
            task_id=f"fanout-{cid}-{lo}", shape="fanout",
            prompt=(f"For customer {cid}, consider every order placed from {lo} to {hi} inclusive. "
                    f"How many of those orders were delivered more than {LATE_DAYS} days after the shipment's "
                    "promised date, and what is the combined order_total of those late orders? "
                    'Submit {"late_orders": <integer>, "late_total": <number>}.'),
            expected={"late_orders": len(late), "late_total": round(sum(o["order_total"] for o in late), 2)},
            needed_tools=("orders__list_orders", "logistics__get_shipment"),
            params={"customer_id": cid, "placed_from": lo, "placed_to": hi, "fanout": len(orders)},
        ))
    return out


def all_tasks(per_shape: int = 4) -> list[Task]:
    return single_tasks(per_shape) + multi_tasks(per_shape) + fanout_tasks(per_shape)


def _num(x: Any) -> float | None:
    try:
        v = float(str(x).replace(",", "").replace("$", "").strip())
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def grade(task: Task, answer: Any) -> tuple[bool, dict[str, bool]]:
    """Exact on strings (case/space-insensitive), within 0.01 on numbers."""
    if not isinstance(answer, dict):
        return False, {k: False for k in task.expected}
    per: dict[str, bool] = {}
    for key, exp in task.expected.items():
        got = answer.get(key)
        if isinstance(exp, (int, float)) and not isinstance(exp, bool):
            g = _num(got)
            per[key] = g is not None and abs(g - exp) <= 0.01 + 1e-9
        else:
            per[key] = isinstance(got, str) and " ".join(got.split()).lower() == str(exp).lower()
    return all(per.values()), per
