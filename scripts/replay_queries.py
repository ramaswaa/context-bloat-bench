"""Offline check: replay Tool Search's recorded multi-hop queries against BM25 with baseline vs retrieval tool text.

Usage: python scripts/replay_queries.py  (from the repo root; offline, no API calls)
"""

import json, os, sys, importlib
sys.path.insert(0, 'src')
NEED = ("hr__get_employee", "orders__list_orders", "catalog__get_product")
def run(mode, path, k):
    os.environ["CTXBENCH_TOOL_TEXT"] = mode
    import ctxbench.tools as T, ctxbench.arch as A
    importlib.reload(T); importlib.reload(A)
    R = [r for r in map(json.loads, open(path)) if r['arch']=='tool_search' and r['shape']=='multi']
    q_hit = {n: 0 for n in NEED}; run_hit = {n: 0 for n in NEED}; nq = 0; allrun = 0
    for r in R:
        ix = A.BM25(T.catalogue(r['tier']))
        got = set()
        for m in r['transcript']:
            for tc in m.get('tool_calls') or []:
                if tc['function']['name'] != 'search_tools': continue
                q = json.loads(tc['function']['arguments']).get('query', ''); nq += 1
                names = [t.name for t in ix.search(q, k)]
                for n in NEED:
                    if n in names: q_hit[n] += 1; got.add(n)
        for n in got: run_hit[n] += 1
        allrun += set(NEED) <= got
    print(f"{mode:9} k={k:2} queries={nq} runs={len(R)} runs retrieving: " + ", ".join(f"{n.split('__')[1]} {run_hit[n]}" for n in NEED) + f" | all three {allrun}")
for path, k in (('results/gpt-4.1-mini/runs.jsonl', 5), ('results/gpt-4.1-mini-ts-k10/runs.jsonl', 10)):
    for mode in ('baseline', 'retrieval'): run(mode, path, k)
