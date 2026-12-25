"""Compare the review list to two simple rules and to fixed-capacity scenarios."""
import csv
from pathlib import Path

results = Path(__file__).resolve().parent / "results"
with (results/"customers.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))
total = sum(int(x["Left"]) for x in rows)
monthly = [x for x in rows if x["Contract"] == "Month-to-month"]
def newest(accounts):
    return sorted(accounts, key=lambda r: (int(r["Months"]), r["Customer"]))[:500]

policies = {
    "Newest monthly": newest(monthly),
    "Newest monthly fibre": newest([r for r in monthly if r["Internet"]=="Fiber optic"]),
    "All monthly contracts": monthly,
    "Monthly contracts up to 12 months": [x for x in monthly if int(x["Months"]) <= 12],
    "Model flags": [x for x in rows if x["Flag"] == "1"],
    **{f"Top {n} scores": rows[:n] for n in (100, 500, 1000, 2000, len(monthly))}}
with (results/"workload.csv").open("w", encoding="utf8",newline="") as f:
    writer = csv.writer(f,lineterminator="\n")
    writer.writerow(["policy","reviewed","left","stayed","missed","precision","recall"])
    for policy, subset in policies.items():
        left=sum(int(x["Left"]) for x in subset)
        writer.writerow([policy,len(subset),left,len(subset)-left,total-left,
                         round(left/len(subset),5),round(left/total,5)])

model_ids = {r["Customer"] for r in policies["Top 500 scores"]}
rule_ids = {r["Customer"] for r in policies["Newest monthly fibre"]}
with (results/"overlap.csv").open("w", encoding="utf8", newline="") as f:
    writer = csv.writer(f,lineterminator="\n")
    writer.writerow(["selection","accounts","departures"])
    for label, ids in [("Both",model_ids & rule_ids),("Model only",model_ids-rule_ids),
                       ("Fibre rule only",rule_ids-model_ids)]:
        writer.writerow([label,len(ids),sum(int(r["Left"]) for r in rows if r["Customer"] in ids)])
