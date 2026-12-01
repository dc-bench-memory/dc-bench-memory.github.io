import json, hashlib, re, os, subprocess, sys
D = sys.argv[1]; OUT = sys.argv[2]
os.makedirs(OUT + "/ex", exist_ok=True)
# One pair per domain whose decision page looks distinct (a product photo, a price/option table,
# a seat or slot grid), chosen from screenshots before looking at any method's score on it,
# while keeping all four change types. RetailDesk is a tool-use API, so it shows text.
PLAN = [("northwind","omit","N207419e8"),("railplan","fail","N2d670fc4"),("tabletop","fact","N7e333ac3"),("gatefold","fail","N1cf6da12"),
        ("carousel","misclick","N852f8f5f"),("deskflow","fact","N985d6676"),("pocketflow","fact","N086f397e"),("retaildesk","omit",None)]
METHODS = [("", "Full history"), ("ledger_events", "DC-Ledger"), ("magentic_dyn", "Magentic-One"), ("memgpt_genq", "MemGPT"), ("acon", "ACON"), ("resum", "ReSum")]
def jl(p): return [json.loads(l) for l in open(p)]
def h(s): return hashlib.sha256(s.encode()).hexdigest()
def label(dt, aid):
    tail = aid.split(".")[-1]
    for pat in [r'(?:link|button|tab|menuitem|radio|checkbox)\s+"([^"]+)"[^\n]*id=(?:nav-|link-|crumb-)?%s\b' % re.escape(aid),
                r'\t([^\t\n]+)\t[^\n]*Goes to step: %s\b' % re.escape(tail),
                r'"text": "([^"]+)"[^\n]*"resource_id": "%s"' % re.escape(aid)]:
        m = re.search(pat, dt)
        if m: return m.group(1)
    return None
def native_labels(d, pid, dt):
    amap = {}
    for a in jl(f"{D}/{d}/{d}_release_arms.jsonl"):
        if a["pair_id"] == pid:
            amap = {v: k for k, v in a["answer_map"].items()} if a.get("answer_map") else {}
            break
    rows = {}
    for line in dt.splitlines():
        f = line.split("\t")
        if len(f) > 3 and f[0].isdigit(): rows[f[0]] = f[2] or f[3]
    els = {}
    for m in re.finditer(r'UI element (\d+): (\{.*\})', dt):
        t = re.search(r'"text": "([^"]+)"', m.group(2)) or re.search(r'"content_description": "([^"]+)"', m.group(2))
        if t: els[m.group(1)] = t.group(1)
    def lab(aid):
        nat = amap.get(aid)
        if not nat: return None
        m = re.search(r"tag_(\d+)", nat)
        if m: return rows.get(m.group(1))
        m = re.search(r'"index": (\d+)', nat)
        if m: return els.get(m.group(1))
        try:
            c = json.loads(nat); args = ", ".join(f'{k}="{v}"' for k, v in c.get("arguments", {}).items()); return f'{c["name"]}({args})'
        except Exception: return nat
    return lab
def pretty(act):
    m = re.search(r'#\s*(.+)$', act)
    if m: return m.group(1)
    m = re.search(r'\(UI element \d+: (.+)\)$', act)
    if m: return "tap " + m.group(1)
    m = re.search(r'"name": "([^"]+)", "arguments": (\{[^}]*\})', act)
    if m:
        args = json.loads(m.group(2)); return m.group(1) + "(" + ", ".join(f'{k}="{v}"' for k, v in args.items()) + ")"
    return act
def visible(l):
    f = l.split("\t")
    if len(f) > 3 and f[0].isdigit(): return f[2] or f[3]          # desktop accessibility row
    m = re.search(r'UI element \d+: \{.*?"text": "([^"]+)"', l)     # mobile UI element
    return m.group(1) if m else l.strip()
def outcome(ta, tb):
    la, lb = ta.splitlines(), tb.splitlines()
    da = [visible(l) for l in la if l not in lb]; da = [x for x in da if 3 < len(x) < 120]
    db = [visible(l) for l in lb if l not in la]; db = [x for x in db if 3 < len(x) < 120]
    return (da[:2], db[:2])
def res(d, cond, kind):
    p = f"{D}/{d}/results/{d}_release{('_'+cond) if cond else ''}_{kind}_reason.jsonl"
    out = {}
    for r in jl(p): out[(r["pair_id"], r["arm"])] = r["correct"] in (True, "True")
    return out
ex = []
for d, typ, forced in PLAN:
    trs = {t["pair_id"]: t for t in jl(f"{D}/{d}/{d}_release_trajectories.jsonl")}
    prs = {p["pair_id"]: p for p in jl(f"{D}/{d}/{d}_release_pairs.jsonl")}
    mem = {m["pair_id"]: m for m in jl(f"{D}/{d}/{d}_release_mem.jsonl")}
    if forced: pid = forced
    else:
        cands = [t for t in trs.values() if t["type"] == typ and len(t["question"]) <= 75 and len(t["choices"]) <= 5
                 and all(len(str(c)) <= 28 for c in t["choices"]) and int(prs[t["pair_id"]].get("recall_distance_a") or 0) >= 5]
        cands.sort(key=lambda t: h("site-example|" + t["pair_id"]))
        pid = cands[0]["pair_id"]
    t, p, m = trs[pid], prs[pid], mem[pid]
    A, B = m["arms"]["A"], m["arms"]["B"]
    i = next(k for k in range(min(len(A), len(B))) if A[k]["action"] != B[k]["action"] or A[k]["text"] != B[k]["text"])
    dt = m["decision_text"]
    nl = native_labels(d, pid, dt) if d in ("deskflow", "pocketflow", "retaildesk") else None
    ans = lambda ids: [{"id": a, "label": (nl(a) if nl else None) or label(dt, a)} for a in ids]
    same = A[i]["action"] == B[i]["action"]
    oa, ob = outcome(A[i]["text"], B[i]["text"]) if same else ([], [])
    shot = None
    png = f"{D}/{d}/screenshots/{t['decision_page_sha']}.png"
    if os.path.exists(png):
        shot = f"static/ex/{d}.jpg"
        w = "440" if d == "pocketflow" else "960"
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "78", "--resampleWidth", w, png, "--out", f"{OUT}/ex/{d}.jpg"], check=True, capture_output=True)
    scores = []
    for cond, name in METHODS:
        a2, a1 = res(d, cond, "arms"), res(d, cond, "probes")
        scores.append({"m": name, "l1": [a1.get((pid, "A")), a1.get((pid, "B"))], "l2": [a2.get((pid, "A")), a2.get((pid, "B"))]})
    ex.append({"domain": d, "pair_id": pid, "type": t["type"], "task": t["task"], "question": t["question"], "choices": t["choices"],
               "label_a": t["label_a"], "label_b": t["label_b"], "answers_a": ans(t["answers_a"]), "answers_b": ans(t["answers_b"]),
               "step": A[i].get("index", i), "n_steps": len(A), "act_a": pretty(A[i]["action"]), "act_b": pretty(B[i]["action"]), "same_action": same, "out_a": oa, "out_b": ob,
               "distance": int(p.get("recall_distance_a") or 0), "shot": shot,
               "screen_text": None if shot else dt[-900:], "scores": scores})
    print(d, pid, t["type"], "| step", i + 1, ex[-1]["act_a"], "||", ex[-1]["act_b"], "| out", oa, ob, "| Q:", t["question"], t["label_a"], "/", t["label_b"], "| L2:", ex[-1]["answers_a"], ex[-1]["answers_b"])
json.dump(ex, open(OUT + "/examples.json", "w"), ensure_ascii=False, indent=0)
