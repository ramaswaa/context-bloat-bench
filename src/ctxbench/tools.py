"""MCP-style tool registry: core tools, confusers, and generated distractors.

Names follow the MCP-gateway convention `<server>__<tool>`. Each tool has a JSON-Schema input
schema (what an MCP server advertises) and a deterministic implementation over `world.py`.

Tiers: the 8 core tools are always present. Larger tiers add tools from one fixed ordering in
which 8 *confusers* (plausible near-misses, such as an account *owner* lookup next to the account
*manager* lookup) are spread out, so a bigger catalogue also means more chances to pick the wrong
tool, as in a real MCP gateway.
"""

from __future__ import annotations

import hashlib
import json
import random
import os
from dataclasses import dataclass
from typing import Any, Callable

from ctxbench.world import build_world


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    params: dict[str, dict[str, Any]]  # name -> JSON schema (+ "required": bool)
    fn: Callable[..., Any]
    kind: str  # core | confuser | distractor

    def input_schema(self) -> dict[str, Any]:
        props = {k: {kk: vv for kk, vv in v.items() if kk != "required"} for k, v in self.params.items()}
        req = [k for k, v in self.params.items() if v.get("required")]
        return {"type": "object", "properties": props, "required": req, "additionalProperties": False}

    @property
    def full_description(self) -> str:
        """Description plus return fields (what an MCP outputSchema would document). Same text in every architecture."""
        ret = RETURNS.get(self.name, DISTRACTOR_RETURNS if self.kind == "distractor" else "")
        text = f"{self.description} Returns {ret}" if ret else self.description
        if tool_text_mode() == "retrieval" and self.name in RETRIEVAL_HINTS:
            text += " " + RETRIEVAL_HINTS[self.name]
        return text

    def openai_schema(self) -> dict[str, Any]:
        return {"type": "function", "function": {"name": self.name, "description": self.full_description,
                                                 "parameters": self.input_schema()}}

    def python_stub(self) -> str:
        args = ", ".join(
            f"{k}: {_PY_TYPES.get(v.get('type'), 'str')}" + ("" if v.get("required") else " = None")
            for k, v in sorted(self.params.items(), key=lambda kv: not kv[1].get("required"))
        )
        return f'def {self.name}({args}) -> dict:\n    """{self.full_description}"""'


RETURNS: dict[str, str] = {
    "support__get_ticket": "{ticket_id, customer_id, subject, priority, status, opened_at, assignee, description, history[]}.",
    "crm__get_customer": "{customer_id, company_name, tier, account_manager_id, billing_address, shipping_address, contacts[], created_at, tags[], notes}.",
    "crm__search_customers": "{results: [{customer_id, company_name, tier}], total}.",
    "hr__get_employee": "{employee_id, full_name, email, title, team, office, phone, skills[]}.",
    "orders__list_orders": "{orders: [{order_id, customer_id, placed_at, lines: [{sku, qty}], order_total, currency, channel, po_number, shipping_address}], count}, sorted by placed_at ascending.",
    "logistics__get_shipment": "{order_id, carrier, tracking_number, promised_date, delivered_date, events[]}.",
    "billing__list_invoices": "{invoices: [{invoice_id, customer_id, issued_at, due_at, status, amount, currency, line_items[], payment_terms}], count}.",
    "catalog__get_product": "{sku, name, unit_price, weight_kg, dimensions_cm, warehouse_stock, compliance[]}.",
    "support__get_ticket_summary": "{ticket_id, subject, severity (S1-S4), state}.",
    "crm__get_account_owner": "{customer_id, sales_owner, role}.",
    "orders__list_recent_orders": "{orders: [...], count, note}.",
    "billing__get_account_balance": "{customer_id, outstanding_balance, currency}.",
    "logistics__get_tracking": "{tracking_number, events[]}.",
    "hr__search_directory": "{people: [{employee_id, full_name, title}]}.",
    "crm__get_contact": "{contact: {name, role, email}, customer_id}.",
    "catalog__search_products": "{products: [{sku, name}]}.",
}
DISTRACTOR_RETURNS = "{tool, request, items: [{id, title, updated_at, owner}]}."

# Intervention arm only (CTXBENCH_TOOL_TEXT=retrieval): "use for" lines naming the questions a core tool answers,
# written once from the tool's purpose, the way an MCP author would document it for search. Look-alikes unchanged.
RETRIEVAL_HINTS = {
    "hr__get_employee": "Use for: turning any employee ID field (account_manager_id, assignee, owner) into a person's "
                        "name, e.g. a customer's account manager or a ticket's support agent.",
    "orders__list_orders": "Use for: a customer's complete order history, including their most recent order (last in the list).",
    "catalog__get_product": "Use for: a product's unit price, weight or stock.",
}


def tool_text_mode() -> str:
    return os.environ.get("CTXBENCH_TOOL_TEXT", "baseline")


def retrieval_hint(name: str) -> str:
    return RETRIEVAL_HINTS.get(name, "") if tool_text_mode() == "retrieval" else ""

_PY_TYPES = {"string": "str", "integer": "int", "number": "float", "boolean": "bool"}


def _s(desc: str, required: bool = True, **extra: Any) -> dict[str, Any]:
    return {"type": "string", "description": desc, "required": required, **extra}


def _err(msg: str) -> dict[str, str]:
    return {"error": msg}


# --------------------------------------------------------------------------- core tools

def get_ticket(ticket_id: str) -> Any:
    t = build_world().tickets.get(ticket_id)
    return t if t else _err(f"ticket {ticket_id} not found")


def get_customer(customer_id: str) -> Any:
    c = build_world().customers.get(customer_id)
    return c if c else _err(f"customer {customer_id} not found")


def search_customers(name_query: str) -> Any:
    q = name_query.lower()
    hits = [{"customer_id": c["customer_id"], "company_name": c["company_name"], "tier": c["tier"]}
            for c in build_world().customers.values() if q in c["company_name"].lower()]
    return {"results": hits[:20], "total": len(hits)}


def get_employee(employee_id: str) -> Any:
    e = build_world().employees.get(employee_id)
    return e if e else _err(f"employee {employee_id} not found")


def list_orders(customer_id: str, placed_from: str | None = None, placed_to: str | None = None) -> Any:
    w = build_world()
    if customer_id not in w.customers:
        return _err(f"customer {customer_id} not found")
    out = [o for o in w.orders.values() if o["customer_id"] == customer_id
           and (placed_from is None or o["placed_at"] >= placed_from)
           and (placed_to is None or o["placed_at"] <= placed_to)]
    out.sort(key=lambda o: o["placed_at"])
    return {"orders": out, "count": len(out)}


def get_shipment(order_id: str) -> Any:
    s = build_world().shipments.get(order_id)
    return s if s else _err(f"no shipment for order {order_id}")


def list_invoices(customer_id: str, status: str | None = None) -> Any:
    w = build_world()
    if customer_id not in w.customers:
        return _err(f"customer {customer_id} not found")
    inv = [i for i in w.invoices.values() if i["customer_id"] == customer_id
           and (status is None or i["status"] == status)]
    return {"invoices": inv, "count": len(inv)}


def get_product(sku: str) -> Any:
    p = build_world().products.get(sku)
    return p if p else _err(f"product {sku} not found")


CORE: list[Tool] = [
    Tool("support__get_ticket", "Get a support ticket by ID, including priority, status, customer and history.",
         {"ticket_id": _s("Ticket ID, e.g. TK-5001")}, get_ticket, "core"),
    Tool("crm__get_customer", "Get a customer account record by customer ID, including tier, addresses, contacts and account manager.",
         {"customer_id": _s("Customer ID, e.g. C-1001")}, get_customer, "core"),
    Tool("crm__search_customers", "Search customer accounts by company name substring.",
         {"name_query": _s("Part of the company name")}, search_customers, "core"),
    Tool("hr__get_employee", "Get an employee profile by employee ID.",
         {"employee_id": _s("Employee ID, e.g. E-101")}, get_employee, "core"),
    Tool("orders__list_orders", "List a customer's orders, optionally within a placed-date range (inclusive, YYYY-MM-DD). Returns full order records.",
         {"customer_id": _s("Customer ID"), "placed_from": _s("Earliest placed date", False),
          "placed_to": _s("Latest placed date", False)}, list_orders, "core"),
    Tool("logistics__get_shipment", "Get the shipment for an order: carrier, promised date, delivered date and tracking events.",
         {"order_id": _s("Order ID, e.g. O-70001")}, get_shipment, "core"),
    Tool("billing__list_invoices", "List a customer's invoices, optionally filtered by status (paid, open, overdue).",
         {"customer_id": _s("Customer ID"), "status": _s("Invoice status filter", False, enum=["paid", "open", "overdue"])},
         list_invoices, "core"),
    Tool("catalog__get_product", "Get a product by SKU, including unit price and stock.",
         {"sku": _s("Product SKU, e.g. SKU-3001")}, get_product, "core"),
]

# --------------------------------------------------------------------------- confusers


def _ticket_summary(ticket_id: str) -> Any:
    t = build_world().tickets.get(ticket_id)
    if not t:
        return _err(f"ticket {ticket_id} not found")
    sev = {"low": "S4", "medium": "S3", "high": "S2", "urgent": "S1"}[t["priority"]]
    return {"ticket_id": ticket_id, "subject": t["subject"], "severity": sev, "state": t["status"]}


def _account_owner(customer_id: str) -> Any:
    w = build_world()
    if customer_id not in w.customers:
        return _err(f"customer {customer_id} not found")
    ids = sorted(w.employees)
    owner = ids[(int(customer_id[2:]) * 7) % len(ids)]  # sales owner: a different person from the AM
    return {"customer_id": customer_id, "sales_owner": w.employees[owner]["full_name"], "role": "sales owner"}


def _recent_orders(customer_id: str) -> Any:
    r = list_orders(customer_id)
    if "error" in r:
        return r
    return {"orders": r["orders"][-10:], "count": min(10, r["count"]), "note": "most recent 10 orders"}


def _account_balance(customer_id: str) -> Any:
    r = list_invoices(customer_id)
    if "error" in r:
        return r
    bal = round(sum(i["amount"] for i in r["invoices"] if i["status"] in ("open", "overdue")), 2)
    return {"customer_id": customer_id, "outstanding_balance": bal, "currency": "USD"}


def _tracking(tracking_number: str) -> Any:
    for s in build_world().shipments.values():
        if s["tracking_number"] == tracking_number:
            return {"tracking_number": tracking_number, "events": s["events"]}
    return _err("tracking number not found")


def _directory(name: str) -> Any:
    q = name.lower()
    return {"people": [{"employee_id": e["employee_id"], "full_name": e["full_name"], "title": e["title"]}
                       for e in build_world().employees.values() if q in e["full_name"].lower()]}


def _contact(email: str) -> Any:
    for c in build_world().customers.values():
        for p in c["contacts"]:
            if p["email"] == email:
                return {"contact": p, "customer_id": c["customer_id"]}
    return _err("contact not found")


def _search_products(query: str) -> Any:
    q = query.lower()
    return {"products": [{"sku": p["sku"], "name": p["name"]} for p in build_world().products.values()
                         if q in p["name"].lower()][:20]}


CONFUSERS: list[Tool] = [
    Tool("support__get_ticket_summary", "Get a short summary of a support ticket (subject, severity, state).",
         {"ticket_id": _s("Ticket ID")}, _ticket_summary, "confuser"),
    Tool("crm__get_account_owner", "Get the owner of a customer account.",
         {"customer_id": _s("Customer ID")}, _account_owner, "confuser"),
    Tool("orders__list_recent_orders", "List a customer's recent orders.",
         {"customer_id": _s("Customer ID")}, _recent_orders, "confuser"),
    Tool("billing__get_account_balance", "Get the outstanding balance on a customer account.",
         {"customer_id": _s("Customer ID")}, _account_balance, "confuser"),
    Tool("logistics__get_tracking", "Get tracking events for a tracking number.",
         {"tracking_number": _s("Carrier tracking number")}, _tracking, "confuser"),
    Tool("hr__search_directory", "Search the staff directory by name.",
         {"name": _s("Part of a person's name")}, _directory, "confuser"),
    Tool("crm__get_contact", "Get a customer contact by email address.",
         {"email": _s("Contact email")}, _contact, "confuser"),
    Tool("catalog__search_products", "Search products by name.",
         {"query": _s("Part of a product name")}, _search_products, "confuser"),
]

# --------------------------------------------------------------------------- distractors

_SERVERS = {
    "calendar": ["event", "room", "availability", "reminder"],
    "docs": ["document", "folder", "template", "comment"],
    "marketing": ["campaign", "segment", "email_blast", "landing_page"],
    "devops": ["deployment", "pipeline", "incident", "runbook"],
    "analytics": ["dashboard", "report", "metric", "funnel"],
    "ledger": ["journal_entry", "account_code", "period_close", "accrual"],
    "procurement": ["purchase_request", "vendor", "rfq", "contract"],
    "legal": ["matter", "nda", "policy", "case_note"],
    "security": ["alert", "access_review", "vulnerability", "audit_log"],
    "facilities": ["desk_booking", "work_order", "visitor", "parking_permit"],
    "recruiting": ["candidate", "requisition", "interview", "offer"],
    "it_assets": ["laptop", "license", "mobile_device", "asset_tag"],
    "payroll": ["payslip", "pay_run", "deduction", "tax_form"],
    "learning": ["course", "enrollment", "certificate", "learning_path"],
    "wiki": ["page", "space", "attachment", "page_history"],
    "chat": ["channel", "message", "thread", "user_status"],
}
_VERBS = [("get", "Get a {noun} by ID."), ("list", "List {noun}s, optionally filtered."),
          ("search", "Search {noun}s by keyword."), ("create", "Create a new {noun}."),
          ("update", "Update fields on an existing {noun}."), ("summarize", "Summarize recent {noun} activity.")]


def _distractor_impl(name: str) -> Callable[..., Any]:
    def impl(**kwargs: Any) -> Any:
        h = hashlib.sha256((name + json.dumps(kwargs, sort_keys=True)).encode()).hexdigest()
        rng = random.Random(h)
        return {
            "tool": name,
            "request": kwargs,
            "items": [{"id": f"{name.split('__')[0][:3].upper()}-{rng.randint(1000, 9999)}",
                       "title": f"{name.split('__')[1].replace('_', ' ')} {rng.randint(1, 500)}",
                       "updated_at": f"2026-{rng.randint(1, 11):02d}-{rng.randint(1, 28):02d}",
                       "owner": f"user{rng.randint(1, 90)}@example-corp.test"} for _ in range(rng.randint(2, 6))],
        }
    return impl


def _distractors() -> list[Tool]:
    out: list[Tool] = []
    for server, nouns in _SERVERS.items():
        for noun in nouns:
            for verb, tmpl in _VERBS:
                name = f"{server}__{verb}_{noun}"
                params: dict[str, dict[str, Any]]
                if verb == "get":
                    params = {f"{noun}_id": _s(f"{noun.replace('_', ' ').title()} ID")}
                elif verb in ("list", "summarize"):
                    params = {"since": _s("ISO date lower bound", False), "limit": {"type": "integer", "description": "Max results", "required": False}}
                elif verb == "search":
                    params = {"query": _s("Keyword")}
                elif verb == "create":
                    params = {"title": _s("Title"), "details": _s("Free-text details", False)}
                else:
                    params = {f"{noun}_id": _s("ID"), "fields_json": _s("JSON object of fields to set")}
                out.append(Tool(name, tmpl.format(noun=noun.replace("_", " ")), params, _distractor_impl(name), "distractor"))
    random.Random(7).shuffle(out)
    return out


DISTRACTORS: list[Tool] = _distractors()


def _extra_order() -> list[Tool]:
    """Distractors with confusers spread through: 2 within tier 16, 4 within 32, 6 within 64, all 8 by 120."""
    slots = {1: 0, 5: 1, 10: 2, 18: 3, 30: 4, 45: 5, 70: 6, 100: 7}
    extras: list[Tool] = []
    d = iter(DISTRACTORS)
    for pos in range(200):
        extras.append(CONFUSERS[slots[pos]] if pos in slots else next(d))
    return extras


EXTRA_ORDER: list[Tool] = _extra_order()
ALL_TOOLS: dict[str, Tool] = {t.name: t for t in CORE + CONFUSERS + DISTRACTORS}
# OpenAI rejects requests with more than 128 tools; Eager adds submit_answer, so the top tier is 120.
TIERS = (8, 16, 32, 64, 120)


def catalogue(n_tools: int) -> list[Tool]:
    """The tool catalogue visible at a tier: core tools first, then the fixed extra ordering."""
    if n_tools < len(CORE):
        raise ValueError(f"tier must include the {len(CORE)} core tools")
    return CORE + EXTRA_ORDER[: n_tools - len(CORE)]


def call_tool(name: str, args: dict[str, Any], allowed: set[str] | None = None) -> Any:
    """Run a tool with argument validation, as an MCP server would."""
    if allowed is not None and name not in allowed:
        return _err(f"unknown tool '{name}'")
    tool = ALL_TOOLS.get(name)
    if tool is None:
        return _err(f"unknown tool '{name}'")
    if not isinstance(args, dict):
        return _err("arguments must be a JSON object")
    unknown = set(args) - set(tool.params)
    missing = [k for k, v in tool.params.items() if v.get("required") and k not in args]
    if unknown or missing:
        return _err(f"invalid arguments: unknown={sorted(unknown)} missing={missing}")
    try:
        return tool.fn(**args)
    except Exception as exc:  # a tool bug must look like a server error, not crash the run
        return _err(f"tool failed: {type(exc).__name__}: {exc}")
