"""Typed receipt plans. This module never reads task text, labels or reference files."""
import operator

COMPARISONS = {"lt": operator.lt, "le": operator.le, "eq": operator.eq,
               "ge": operator.ge, "gt": operator.gt}
FIELDS = {"sum": set(), "lookup": {"key"}, "filter": {"cmp", "limit"},
          "sort": {"direction", "tie", "take"}}


def execute(plan, receipt):
    if not isinstance(plan, dict) or not isinstance(plan.get("op"), str):
        raise ValueError("missing plan")
    op = plan["op"]
    if op not in FIELDS or set(plan) != FIELDS[op] | {"op"}:
        raise ValueError("invalid arguments")
    rows = list(receipt)
    if op == "sum":
        result = sum(r["value"] for r in rows)
    elif op == "lookup":
        rows = [r for r in rows if r["label"] == plan["key"]]
        if len(rows) != 1:
            raise ValueError("unknown key")
        result = rows[0]["value"]
    elif op == "filter":
        if plan["cmp"] not in COMPARISONS or type(plan["limit"]) is not int:
            raise ValueError("invalid predicate")
        compare = COMPARISONS[plan["cmp"]]
        rows = [r for r in rows if compare(r["value"], plan["limit"])]
        result = [r["label"] for r in rows]
    else:
        direction, tie, take = (plan[k] for k in ("direction", "tie", "take"))
        if direction not in ("asc", "desc") or tie not in ("input", "label_asc", "label_desc"):
            raise ValueError("invalid ordering")
        if take is not None and (type(take) is not int or take < 0):
            raise ValueError("invalid take")
        if tie != "input":
            rows.sort(key=lambda r: r["label"], reverse=tie == "label_desc")
        rows.sort(key=lambda r: r["value"], reverse=direction == "desc")
        rows = rows[:take]
        result = [r["label"] for r in rows]
    return {"rows": [r["row"] for r in rows], "result": result}
