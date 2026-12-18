"""Write one HTML page comparing models from the results of eval runs.

python -m evals.assistant.dashboard [--split dev|holdout] [run ...]
Per model it shows the result with the most cases, then the latest. With --split, every model
is scored on only the cases of that split, so models run on different sets stay comparable.
"""

import json
import sys
from html import escape
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).parent
RESULTS = HERE / "results"

STYLE = """
:root{--s:#fff;--t:#191919;--t2:#666;--g:#e6e6e6;--bar:#257de0;--ok:#0aac23;--bad:#dc3c3d}
@media(prefers-color-scheme:dark){:root{--s:#191919;--t:#efefef;--t2:#9c9c9c;--g:#333;--bar:#338ced}}
body{background:var(--s);color:var(--t);font:14px system-ui,sans-serif;margin:32px;max-width:1200px}
h2{font-size:16px;margin:32px 0 8px}p.n{color:var(--t2);margin:0 0 12px}
table{border-collapse:collapse}td,th{padding:4px 10px;text-align:left;border-bottom:1px solid var(--g)}
th{color:var(--t2);font-weight:500}td.num{text-align:right;font-variant-numeric:tabular-nums}
.row{display:grid;grid-template-columns:260px 1fr 70px;align-items:center;gap:8px;margin:4px 0}
.track{height:14px}.fill{height:14px;background:var(--bar);border-radius:0 4px 4px 0}
.m td{padding:2px 4px;text-align:center;border:0}.m td.id{text-align:left;color:var(--t2)}
.c{display:inline-block;width:22px;height:18px;border-radius:4px;color:#fff;font-size:12px;line-height:18px}
.ok{background:var(--ok)}.bad{background:var(--bad)}.na{color:var(--t2)}
.h td{width:70px;text-align:center;border:2px solid var(--s);font-variant-numeric:tabular-nums}
"""


def load(runs: list[str], split: str | None = None) -> dict[str, dict]:
    splits = {
        c["id"]: c.get("split", "dev")
        for c in json.loads((HERE / "journeys.json").read_text())["cases"]
    }
    latest: dict[str, dict] = {}
    for path in sorted(RESULTS.glob("*.json")):
        data = json.loads(path.read_text())
        if "model" not in data or (runs and data.get("run") not in runs):
            continue
        if split:
            data["cases"] = [c for c in data["cases"] if splits.get(c["id"]) == split]
            if not data["cases"]:
                continue
            data["summary"] = {
                key: mean(float(c[field]) for c in data["cases"])
                for key, field in (
                    ("mean_pass_rate", "pass_rate"),
                    ("pass_hat_k", "pass_hat_k"),
                )
            }
        best = latest.get(data["model"])
        if not best or (len(data["cases"]), data["timestamp"]) >= (
            len(best["cases"]),
            best["timestamp"],
        ):
            latest[data["model"]] = data
    return dict(
        sorted(latest.items(), key=lambda m: -m[1]["summary"]["mean_pass_rate"])
    )


def bars(rows: list[tuple[str, float, str]], top: float) -> str:
    return "".join(
        f'<div class="row" title="{escape(name)}: {label}"><span>{escape(name)}</span>'
        f'<div class="track"><div class="fill" style="width:{100 * value / top:.1f}%"></div></div>'
        f'<span class="num">{label}</span></div>'
        for name, value, label in rows
    )


def shade(rate: float) -> str:
    light = 95 - 55 * rate
    ink = "#fff" if light < 62 else "#191919"
    return f"background:hsl(212 75% {light:.0f}%);color:{ink}"


def page(models: dict[str, dict]) -> str:
    journeys = {
        c["id"]: c for c in json.loads((HERE / "journeys.json").read_text())["cases"]
    }
    names = list(models)
    cases = {m: {c["id"]: c for c in d["cases"]} for m, d in models.items()}
    ids = sorted(
        {i for c in cases.values() for i in c},
        key=lambda i: list(journeys).index(i) if i in journeys else 1e9,
    )
    latency = {
        m: median(c["median_latency_s"] for c in d["cases"]) for m, d in models.items()
    }

    summary = "".join(
        f"<tr><td>{escape(m)}</td><td class=num>{len(d['cases'])}</td><td class=num>{d['reps']}</td>"
        f"<td class=num>{d['summary']['mean_pass_rate']:.0%}</td><td class=num>{d['summary']['pass_hat_k']:.0%}</td>"
        f"<td class=num>{latency[m]:.1f} s</td><td>{escape(d['run'])}</td><td>{d['timestamp'][:16]}</td>"
        f"<td>{escape(d.get('git_sha', ''))}</td></tr>"
        for m, d in models.items()
    )

    groups: dict[str, list[str]] = {}
    for i in ids:
        tags = journeys.get(i, {}).get("tags", []) or ["untagged"]
        for tag in tags:
            groups.setdefault(tag, []).append(i)
        groups.setdefault(f"topic: {i.split('-')[0]}", []).append(i)
    groups = {
        g: m for g, m in groups.items() if not g.startswith("topic: ") or len(m) >= 3
    }
    heat = "".join(
        f"<tr><td>{escape(tag)} <span class=na>({len(members)})</span></td>"
        + "".join(
            (
                lambda got: (
                    f'<td style="{shade(sum(got) / len(got))}" title="{escape(m)} on {escape(tag)}: {sum(got):g} of {len(got)}">{sum(got) / len(got):.0%}</td>'
                    if got
                    else "<td class=na>–</td>"
                )
            )([cases[m][i]["pass_rate"] for i in members if i in cases[m]])
            for m in names
        )
        + "</tr>"
        for tag, members in sorted(groups.items())
    )

    def cell(m: str, i: str) -> str:
        c = cases[m].get(i)
        if not c:
            return "<td class=na>–</td>"
        fails = [
            f for t in c["trials"] for turn in t["turns"] for f in turn["failures"]
        ]
        answer = c["trials"][0]["turns"][-1].get("answer", "")[:400]
        tip = escape(
            f"{m}\n{c['passes']}/{c['k']} passed\n"
            + "\n".join(fails[:6])
            + f"\n\nAnswer: {answer}"
        )
        ok = c["pass_rate"] == 1
        mark = "✓" if ok else ("✗" if c["passes"] == 0 else f"{c['passes']}")
        return f'<td title="{tip}"><span class="c {"ok" if ok else "bad"}">{mark}</span></td>'

    matrix = "".join(
        f'<tr><td class=id title="{escape(journeys.get(i, {}).get("turns", [{}])[0].get("say", ""))}">{escape(i)}</td>'
        + "".join(cell(m, i) for m in names)
        + "</tr>"
        for i in ids
    )
    head = "".join(
        f"<th title='{escape(m)}'>{escape(m.split('/')[-1])}</th>" for m in names
    )

    return f"""<!DOCTYPE html><html><head><meta charset=utf-8><title>Portal AI eval</title><style>{STYLE}</style></head><body>
<h1>Portal AI eval</h1>
<table><tr><th>Model</th><th>Cases</th><th>Reps</th><th>Pass rate</th><th>pass^k</th><th>Median latency</th><th>Run</th><th>When (UTC)</th><th>Commit</th></tr>{summary}</table>
<h2>Pass rate</h2><p class=n>Share of trials that passed every check, over all cases.</p>
{bars([(m, d["summary"]["mean_pass_rate"], f"{d['summary']['mean_pass_rate']:.0%}") for m, d in models.items()], 1)}
<h2>Median latency per case</h2><p class=n>Seconds until the full answer, median over cases.</p>
{bars([(m, latency[m], f"{latency[m]:.1f} s") for m in names], max(latency.values()))}
<h2>Pass rate by tag and topic</h2><p class=n>Darker is better. Hover for counts.</p>
<table class=h><tr><th>Tag</th>{head}</tr>{heat}</table>
<h2>Every case</h2><p class=n>✓ passed every rep, ✗ none, a number for some. Hover a cell for the failed checks and the answer; hover a case for the question.</p>
<table class=m><tr><th></th>{head}</tr>{matrix}</table>
</body></html>"""


if __name__ == "__main__":
    out = RESULTS / "dashboard.html"
    args = sys.argv[1:]
    split = None
    if "--split" in args:
        at = args.index("--split")
        split = args[at + 1]
        del args[at : at + 2]
    out.write_text(page(load(args, split)))
    print(out)
