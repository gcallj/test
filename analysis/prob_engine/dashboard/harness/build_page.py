"""Build harness/page.html: the dashboard with its scripts and the report's JSON inlined,
on a mock of the Data type runtime (mockdash.js) and stand-in theme tokens (theme.css).

    python analysis/prob_engine/dashboard/harness/build_page.py [--report output/prob_engine_report]
    python analysis/prob_engine/dashboard/harness/build_page.py --page se.html --report output/prob_engine_report_se

Needs d3 in harness/node_modules (npm install, in this folder).
"""
import argparse
import json
import re
from pathlib import Path

H = Path(__file__).resolve().parent
DASH = H.parent
ROOT = DASH.parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=str(ROOT / "output" / "prob_engine_report"))
    ap.add_argument("--page", default="index.html", help="the page to build: index.html (B3) or se.html (Sweden)")
    args = ap.parse_args()
    rep = Path(args.report)
    data = {}
    for f in sorted(rep.glob("*.json")):
        if f.stem == "validation":
            continue
        data[f.stem] = json.loads(f.read_text(encoding="utf-8"))["rows"]
    if not data:
        raise SystemExit(f"no report JSON in {rep}: run analysis.prob_engine.report first")
    d3 = (H / "node_modules" / "d3" / "dist" / "d3.min.js").read_text(encoding="utf-8")
    body = (DASH / args.page).read_text(encoding="utf-8")
    body = re.sub(r'<script src="([a-z0-9_-]+\.js)"></script>',
                  lambda m: "<script>" + (DASH / m.group(1)).read_text(encoding="utf-8") + "</script>", body)
    body = re.sub(r'<link rel="stylesheet" href="([a-z0-9_-]+\.css)">',
                  lambda m: "<style>" + (DASH / m.group(1)).read_text(encoding="utf-8") + "</style>", body)
    page = ('<!doctype html><html><head><meta charset="utf-8">'
            f"<script>{d3}</script>"
            f"<script>window.__DATA={json.dumps(data, ensure_ascii=False)};</script>"
            f"<script>{(H / 'mockdash.js').read_text(encoding='utf-8')}</script>"
            f"<style>{(H / 'theme.css').read_text(encoding='utf-8')}</style></head><body>"
            f'<div id="root">{body}</div>'
            "<script>window.dash.__rerun(); window.dash.__watch && window.dash.__watch();</script></body></html>")
    (H / "page.html").write_text(page, encoding="utf-8")
    print("page.html", len(page), "bytes,", len(data), "datasets")


if __name__ == "__main__":
    main()
