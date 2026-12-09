"""Deterministic synthetic company data behind the benchmark tools.

Everything is generated from a fixed seed, so the sandbox subprocess (Code Mode) and the
in-process tools (Eager / Tool Search) see exactly the same records, and ground-truth answers
are computed from the same data.

Records are deliberately bulky (addresses, notes, history, tracking events), like real API
payloads: that bulk is the context cost being measured.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

SEED = 20261209
YEAR_START = date(2026, 1, 1)

FIRST = ["Ava", "Liam", "Maya", "Noah", "Zara", "Ethan", "Priya", "Lucas", "Mei", "Omar",
         "Sofia", "Arjun", "Elena", "Kofi", "Hana", "Diego", "Ines", "Ravi", "Chloe", "Tomas"]
LAST = ["Patel", "Okafor", "Novak", "Silva", "Chen", "Murphy", "Haddad", "Kowalski", "Tanaka",
        "Reyes", "Byrne", "Iyer", "Larsen", "Mensah", "Duarte", "Fischer", "Nair", "Walsh"]
COMPANY_A = ["Northwind", "Bluepeak", "Ironbark", "Cobalt", "Silverline", "Redwood", "Lumen",
             "Harbor", "Quartz", "Summit", "Brightwater", "Granite", "Evergreen", "Falcon"]
COMPANY_B = ["Logistics", "Health", "Foods", "Systems", "Retail", "Energy", "Labs", "Media",
             "Freight", "Analytics", "Pharma", "Textiles"]
CITIES = ["Dublin", "Austin", "Pune", "Lisbon", "Toronto", "Leeds", "Osaka", "Denver", "Cork"]
CARRIERS = ["DHL", "UPS", "FedEx", "An Post", "DPD"]
PRIORITIES = ["low", "medium", "high", "urgent"]
TICKET_STATUS = ["open", "pending", "resolved", "closed"]
SUBJECTS = ["Login failures after SSO change", "Invoice total does not match PO",
            "Shipment arrived damaged", "API rate limit errors", "Request to change billing contact",
            "Missing items in delivery", "Export to CSV times out", "Webhook retries flooding endpoint"]


@dataclass
class World:
    employees: dict[str, dict[str, Any]] = field(default_factory=dict)
    customers: dict[str, dict[str, Any]] = field(default_factory=dict)
    products: dict[str, dict[str, Any]] = field(default_factory=dict)
    tickets: dict[str, dict[str, Any]] = field(default_factory=dict)
    orders: dict[str, dict[str, Any]] = field(default_factory=dict)
    shipments: dict[str, dict[str, Any]] = field(default_factory=dict)
    invoices: dict[str, dict[str, Any]] = field(default_factory=dict)


def _addr(rng: random.Random) -> dict[str, str]:
    return {
        "line1": f"{rng.randint(1, 400)} {rng.choice(['Main', 'Quay', 'Market', 'Oak', 'Mill'])} Street",
        "city": rng.choice(CITIES),
        "postcode": f"{rng.choice('ABDEFH')}{rng.randint(10, 99)} {rng.randint(1, 9)}{rng.choice('XYZQ')}{rng.choice('KLMN')}",
        "country": rng.choice(["IE", "US", "IN", "PT", "CA", "GB", "JP"]),
    }


def _person(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def _iso(d: date) -> str:
    return d.isoformat()


@lru_cache(maxsize=1)
def build_world() -> World:
    rng = random.Random(SEED)
    w = World()

    for i in range(1, 19):
        eid = f"E-{100 + i}"
        name = _person(rng)
        w.employees[eid] = {
            "employee_id": eid,
            "full_name": name,
            "email": name.lower().replace(" ", ".") + "@example-corp.test",
            "title": rng.choice(["Account Manager", "Senior Account Manager", "Customer Success Lead"]),
            "team": rng.choice(["EMEA Enterprise", "NA Mid-Market", "APAC Growth"]),
            "office": _addr(rng),
            "phone": f"+1-555-{rng.randint(1000, 9999)}",
            "skills": rng.sample(["negotiation", "renewals", "onboarding", "escalations", "analytics",
                                  "contracts", "forecasting", "upsell"], 4),
        }
    emp_ids = list(w.employees)

    for i in range(1, 61):
        sku = f"SKU-{3000 + i}"
        w.products[sku] = {
            "sku": sku,
            "name": f"{rng.choice(['Pro', 'Lite', 'Max', 'Edge', 'Core'])} {rng.choice(['Router', 'Sensor', 'Gateway', 'Panel', 'Cable', 'Module'])} {rng.randint(10, 99)}",
            "unit_price": round(rng.uniform(15, 900), 2),
            "weight_kg": round(rng.uniform(0.1, 20), 2),
            "dimensions_cm": [rng.randint(5, 80) for _ in range(3)],
            "warehouse_stock": {c: rng.randint(0, 500) for c in ["DUB", "AUS", "PNQ"]},
            "compliance": rng.sample(["CE", "FCC", "RoHS", "UKCA", "BIS"], 3),
        }
    skus = list(w.products)

    for i in range(1, 41):
        cid = f"C-{1000 + i}"
        heavy = i <= 8  # a few high-volume accounts make the fan-out tasks
        w.customers[cid] = {
            "customer_id": cid,
            "company_name": f"{rng.choice(COMPANY_A)} {rng.choice(COMPANY_B)} {i}",
            "tier": rng.choice(["gold", "silver", "bronze"]) if not heavy else "platinum",
            "account_manager_id": rng.choice(emp_ids),
            "billing_address": _addr(rng),
            "shipping_address": _addr(rng),
            "contacts": [{"name": _person(rng), "role": r, "email": f"{r}{i}@customer{i}.test"}
                         for r in ("procurement", "finance", "it")],
            "created_at": _iso(date(2019 + rng.randint(0, 6), rng.randint(1, 12), rng.randint(1, 28))),
            "tags": rng.sample(["renewal-q3", "beta", "high-touch", "net-60", "eu-data", "reseller"], 3),
            "notes": "Prefers email contact. Quarterly business review scheduled. "
                     "Escalations route through the customer success lead before engineering.",
        }

        # Orders: heavy accounts ~160/year, others ~12/year.
        n_orders = rng.randint(150, 170) if heavy else rng.randint(8, 16)
        for _ in range(n_orders):
            oid = f"O-{len(w.orders) + 70001}"
            placed = YEAR_START + timedelta(days=rng.randint(0, 333))
            lines = [{"sku": s, "qty": rng.randint(1, 12)} for s in rng.sample(skus, rng.randint(1, 4))]
            total = round(sum(w.products[l["sku"]]["unit_price"] * l["qty"] for l in lines), 2)
            w.orders[oid] = {
                "order_id": oid,
                "customer_id": cid,
                "placed_at": _iso(placed),
                "lines": lines,
                "order_total": total,
                "currency": "USD",
                "channel": rng.choice(["portal", "edi", "sales-rep", "api"]),
                "po_number": f"PO-{rng.randint(100000, 999999)}",
                "shipping_address": w.customers[cid]["shipping_address"],
            }
            promised = placed + timedelta(days=rng.randint(2, 7))
            delay = rng.choice([0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 8])
            delivered = promised + timedelta(days=delay)
            w.shipments[oid] = {
                "order_id": oid,
                "carrier": rng.choice(CARRIERS),
                "tracking_number": f"TRK{rng.randint(10**9, 10**10 - 1)}",
                "promised_date": _iso(promised),
                "delivered_date": _iso(delivered),
                "events": [
                    {"at": _iso(placed + timedelta(days=d)), "status": s, "location": rng.choice(CITIES)}
                    for d, s in ((0, "label_created"), (1, "picked_up"), (2, "in_transit"),
                                 ((delivered - placed).days, "delivered"))
                ],
            }

        for _ in range(rng.randint(5, 12)):
            iid = f"INV-{len(w.invoices) + 9001}"
            issued = YEAR_START + timedelta(days=rng.randint(0, 333))
            w.invoices[iid] = {
                "invoice_id": iid,
                "customer_id": cid,
                "issued_at": _iso(issued),
                "due_at": _iso(issued + timedelta(days=30)),
                "status": rng.choice(["paid", "paid", "open", "overdue"]),
                "amount": round(rng.uniform(200, 25000), 2),
                "currency": "USD",
                "line_items": [{"description": f"Services period {k}", "amount": None} for k in range(1, 4)],
                "payment_terms": rng.choice(["net-30", "net-45", "net-60"]),
            }

    cust_ids = list(w.customers)
    for i in range(1, 161):
        tid = f"TK-{5000 + i}"
        opened = YEAR_START + timedelta(days=rng.randint(0, 333))
        w.tickets[tid] = {
            "ticket_id": tid,
            "customer_id": rng.choice(cust_ids),
            "subject": rng.choice(SUBJECTS),
            "priority": rng.choice(PRIORITIES),
            "status": rng.choice(TICKET_STATUS),
            "opened_at": _iso(opened),
            "assignee": _person(rng),
            "description": (
                "Customer reports the issue is reproducible across several users. Attached logs show "
                "intermittent failures during business hours. Workaround applied temporarily; root "
                "cause analysis pending with the platform team."
            ),
            "history": [
                {"at": _iso(opened + timedelta(days=k)), "actor": _person(rng),
                 "note": rng.choice(["Requested logs", "Escalated to tier 2", "Customer replied",
                                     "Waiting on engineering", "Applied workaround"])}
                for k in range(rng.randint(2, 5))
            ],
        }
    return w
