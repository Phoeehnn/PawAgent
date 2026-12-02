"""Re-score each recorded generation under the original and counterfactual reward."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from audit_preferences import probe
from reward import deliver, encoded, reward


def main():
    data = (HERE / "samples.jsonl").read_text(encoding="utf-8")
    fingerprint = hashlib.sha256(data.encode("utf-8")).hexdigest()
    if fingerprint != "cd567aad027504f49ec448ca9f8b3f54abb5511fe85a028e815c424ab9e3f35c":
        raise ValueError("Sample fingerprint mismatch")
    executable = original_total = joint_total = total = 0
    disagreements = []
    for line in data.splitlines():
        case = json.loads(line)
        receipt, gold = case["receipt"], case["gold_plan"]
        if encoded(deliver(gold, receipt)["result"]) != encoded(case["target"]):
            raise ValueError(f"Gold delivery mismatch for {case['id']}")
        for sample in case["samples"]:
            total += 1
            text = sample["text"]
            try:
                plan = json.loads(text)
                deliver(plan, receipt)
                executable += 1
            except (ValueError, TypeError, KeyError):
                pass
            original = int(reward(text, receipt, case["target"]))
            witness = probe(case["probe_ticket"], plan, gold, receipt) if original else None
            joint = int(original and witness is None)
            if [original, joint] != sample["recorded_scores"] or encoded(witness) != encoded(sample.get("witness")):
                raise ValueError(f"Score or witness mismatch for {case['id']} draw {sample['draw']}")
            original_total += original
            joint_total += joint
            if original != joint:
                disagreements.append((case["id"], sample["draw"]))
                print(f"{case['id']} draw {sample['draw']}  {original} -> {joint}  {encoded(witness)}")
    print(f"Executable {executable}/{total}; original {original_total}/{total}; "
          f"joint {joint_total}/{total}; changed {len(disagreements)}/{total}")
    if (executable, original_total, joint_total, total, disagreements) != (48, 26, 24, 48, [("S02", 1), ("S05", 2)]):
        raise ValueError("Unexpected panel totals")


if __name__ == "__main__":
    main()
