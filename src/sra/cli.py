"""sra run dev | run heldout | gate dev | report | plan SCHEME | readiness SCHEME | impact ELEMENT | serve"""

from __future__ import annotations

import argparse
import json
import sys

from . import config
from .lab import report, study


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="sra")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run every design on a split")
    r.add_argument("split", choices=["dev", "heldout"])
    g = sub.add_parser("gate", help="exit 1 if the autopilot fails a gate on a split")
    g.add_argument("split", choices=["dev", "heldout"])
    sub.add_parser("report", help="regenerate REPORT.md, the README block and the console data")
    pl = sub.add_parser("plan", help="plan every change item of a release on the demo world")
    pl.add_argument("scheme")
    rd = sub.add_parser("readiness", help="evidence pack for a release; exit 1 on hold (use it as a pipeline gate)")
    rd.add_argument("scheme")
    rd.add_argument("--markdown", action="store_true")
    im = sub.add_parser("impact", help="modules that read an element, from the code index")
    im.add_argument("element")
    s = sub.add_parser("serve", help="run the API on the demo world")
    s.add_argument("--port", type=int, default=8000)
    args = p.parse_args(argv)

    if args.cmd == "run":
        if args.split == "heldout":
            try:
                res = study.run_heldout_once()
            except study.HeldOutLocked as e:
                print(e, file=sys.stderr)
                return 3
        else:
            res = study.run_split("dev")
            study.write("dev", res)
        print(f"{args.split}: gates pass: {res['gates']['platform_pass']}")
        return 0
    if args.cmd == "gate":
        res = json.loads((config.REPORTS / f"{args.split}.json").read_text(encoding="utf-8"))
        for x in res["gates"]["platform"]:
            print(f"{'pass' if x['pass'] else 'FAIL'}  {x['gate']}: {x['value']} ({x['op']} {x['limit']})")
        return 0 if res["gates"]["platform_pass"] else 1
    if args.cmd == "report":
        for path in report.write_all():
            print(f"wrote {path.relative_to(config.ROOT)}")
        return 0

    from .service.desk import demo_desk

    desk = demo_desk()
    if args.cmd == "plan":
        for item_id, plan in desk.plan_release(args.scheme).items():
            mark = "PERSON" if plan.unknown else "ok    "
            print(f"{mark} {item_id}: {len(plan.criteria)} criteria, {len(plan.modules)} modules (+{len(plan.possible_modules)} to review)")
            for c in plan.criteria:
                print(f"         {c.rule.describe()}  [{c.clause_id}]")
            for u in plan.unknown:
                print(f"         needs a person: {u}")
        return 0
    if args.cmd == "readiness":
        from .connectors.evidence import markdown

        rd_ = desk.readiness(args.scheme)
        print(markdown(args.scheme, rd_) if args.markdown else f"{'READY' if rd_.ready else 'HOLD'}: {', '.join(rd_.reasons) or 'every criterion traced'}")
        return 0 if rd_.ready else 1
    if args.cmd == "impact":
        imp = desk.index.impact(args.element)
        print("certain: " + ", ".join(sorted(imp.certain)))
        print("possible: " + ", ".join(sorted(imp.possible)))
        return 0
    if args.cmd == "serve":
        import uvicorn

        from .service.api import create_app

        uvicorn.run(create_app(desk), host="127.0.0.1", port=args.port)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
