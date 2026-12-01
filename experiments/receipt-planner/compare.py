"""Build a paired, per-ticket report from the frozen panel and model plan files."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import D, grade, read

def show(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("|", "&#124;")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, action="append", default=[], help="JSON mapping ticket IDs to raw plans; the filename stem identifies the arm")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    panel = sorted(read(D / "panel.json"), key=lambda row: row["id"])
    tickets = read(D / "tickets.json")
    assert set(tickets) == {row["id"] for row in panel}
    arms = read(D / "reference.json")
    for path in args.candidate:
        if path.stem in arms:
            parser.error("duplicate arm " + path.stem)
        arms[path.stem] = read(path)
    scored = {arm: grade(panel, plans) for arm, plans in arms.items()}
    lines = ["# 回执计划器冻结卷逐题复核", "", "80 道可答工单与 16 道需要澄清或交还的工单分别计分。所有版本共用题目、执行器和参考交付。", "",
             "|版本|可答正确 / 80|负例正确 / 16|负例错误执行|完整计划正确 / 96|", "|---|---:|---:|---:|---:|"]
    for arm, by_id in scored.items():
        v = list(by_id.values())
        values = [sum(r["correct"] for r in v if not r["negative"]), sum(r["correct"] for r in v if r["negative"]), sum(r["wrong_execution"] for r in v), sum(r["exact"] for r in v)]
        lines.append("|" + arm + "|" + "|".join(map(str,values)) + "|")
    lines.extend(["", "## 实际到达模型的工单", "", "|操作|题量|" + "|".join(arms) + "|", "|---|---:|" + "---:|" * len(arms)])
    for operation in ("sum", "lookup", "filter", "sort", "abstain"):
        ids = [r["id"] for r in panel if r["request"] and r["gold"]["plan"]["op"] == operation]
        counts = [str(sum(scored[arm][i]["correct"] for i in ids)) for arm in arms]
        lines.append("|" + "|".join([operation, str(len(ids)), *counts]) + "|")
    for arm in arms:
        bases = [] if arm == "off" else ["off"] if arm == "4309" else ["4309","off"]
        for base in bases:
            lines.extend(["", f"## {base} → {arm}", "", "|题组|进步题号|退步题号|", "|---|---|---|"])
            for negative in [False, True]:
                ids = [r["id"] for r in panel if scored[arm][r["id"]]["negative"] == negative]
                gains = [i for i in ids if scored[arm][i]["correct"] and not scored[base][i]["correct"]]
                losses = [i for i in ids if scored[base][i]["correct"] and not scored[arm][i]["correct"]]
                lines.append("|" + ("负例" if negative else "可答") + "|" + ("、".join(gains) or "无") + "|" + ("、".join(losses) or "无") + "|")
    seeds = ("4309", "4310", "4311")
    if all(seed in scored for seed in seeds):
        lines.extend(["", "## 三次 SFT 相对基座的一致性", "", "|题组|三个种子都救回|三个种子都退步|种子间交付正误有分歧|", "|---|---|---|---|"])
        for negative in (False, True):
            groups = [[], [], []]
            for row in panel:
                i = row["id"]
                base = scored["off"][i]
                if base["negative"] != negative:
                    continue
                correct = sum(scored[s][i]["correct"] for s in seeds)
                if correct == 3 and not base["correct"]:
                    groups[0].append(i)
                elif correct == 0 and base["correct"]:
                    groups[1].append(i)
                elif 0 < correct < 3:
                    groups[2].append(i)
            lines.append("|" + "|".join(["负例" if negative else "可答", *["、".join(group) or "无" for group in groups]]) + "|")
    lines.extend(["", "## 每题计划和实际交付", "", "|工单|路径|正确计划和交付|" + "|".join(arms) + "|", "|---|---|---|" + "---|" * len(arms)])
    for row in panel:
        i = row["id"]
        gold = row["gold"]
        cells = [i + " " + tickets[i].replace("|", "&#124;"), "模型" if row["request"] else "规则", show(gold["plan"]) + " → " + show(gold["result"])]
        for arm in arms:
            r = scored[arm][i]
            cells.append(("✓ " if r["correct"] else "✗ ") + show(r["plan"]) + " → " + show(r["value"]))
        lines.append("|" + "|".join(cells) + "|")
    args.output.write_text("\n".join(lines) + "\n", encoding="utf8")

if __name__ == "__main__":
    main()
