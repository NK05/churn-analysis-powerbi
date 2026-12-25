"""Check exported results and cross-check the report model without Power BI Desktop."""
from pathlib import Path
import json, hashlib, base64, csv, re, zlib, math
from collections import Counter

root = Path(__file__).resolve().parent
read = lambda p: json.loads((root/p).read_text(encoding="utf8"))
src = next((root/"data/raw").glob("*.csv"))
raw = list(csv.DictReader(src.open(encoding="utf-8-sig")))
csv_path = root/"results/customers.csv"
rows = list(csv.DictReader(csv_path.open(encoding="utf8")))
actual = {r["customerID"]: r["Churn"] == "Yes" for r in raw}
assert len(rows) == len(raw) == len(actual) == len(set(r["Customer"] for r in rows)) == 7043
metrics = read("results/metrics.json")
assert {int(r["Fold"]) for r in rows} == set(range(1,6))
counts = Counter()
for row in rows:
    cut = float(row["Cutoff"])
    score = float(row["Score"])
    assert 0 <= score <= 1
    assert cut == metrics["folds"][int(row["Fold"])-1]["cutoff"]
    flag = score >= cut
    left = actual[row["Customer"]]
    assert flag == int(row["Flag"]) and left == int(row["Left"])
    assert int(row["Hit"]) == (left and flag)
    counts[("t" if left == flag else "f")+("p" if flag else "n")] += 1
for key, value in counts.items():
    assert metrics[key] == value
assert metrics["flagged"] == counts["tp"] + counts["fp"]
assert metrics["left"] == counts["tp"] + counts["fn"]
assert math.isclose(metrics["precision"], counts["tp"]/metrics["flagged"])
assert math.isclose(metrics["recall"], counts["tp"]/metrics["left"])
assert all(float(a["Score"]) >= float(b["Score"]) for a,b in zip(rows,rows[1:]))
for name in ["Contract","Tenure","Internet","Support","Payment","Price"]:
    for group in csv.DictReader((root/"results"/(name+".csv")).open(encoding="utf8")):
        subset = [r for r in rows if r[name] == group[name]]
        assert int(group["customers"]) == len(subset)
        assert int(group["left"]) == sum(int(r["Left"]) for r in subset)
        assert int(group["flagged"]) == sum(int(r["Flag"]) for r in subset)

assert rows == sorted(rows,key=lambda r:(-float(r["Score"]),r["Customer"]))
monthly=[r for r in raw if r["Contract"]=="Month-to-month"]
fibre=[r for r in monthly if r["InternetService"]=="Fiber optic"]
def first(group):
    return sorted(group,key=lambda r:(int(r["tenure"]),r["customerID"]))[:500]
work={r["policy"]:r for r in csv.DictReader((root/"results/workload.csv").open())}
for name, ids, expected in [
    ("Newest monthly",[x["customerID"] for x in first(monthly)],322),
    ("Newest monthly fibre",[x["customerID"] for x in first(fibre)],379),
    ("Top 500 scores",[x["Customer"] for x in rows[:500]],391),
    ("Model flags",[x["Customer"] for x in rows if int(x["Flag"])],1479)]:
    assert sum(actual[i] for i in ids)==expected
    assert [int(work[name][k]) for k in ("reviewed","left","stayed","missed")]==[len(ids),expected,len(ids)-expected,1869-expected]
assert sum(int(x["Flag"]) for x in rows[2852:])==22
assert sum(x["Internet"]=="Fiber optic" for x in rows[:500])==491
print("Scores, flags, selection rules and workloads verified.")
model=read("powerbi/Retention.SemanticModel/model.bim")["model"]
tables={t["name"]:t for t in model["tables"]}
expr=lambda key: "\n".join(tables[key]["partitions"][0]["source"]["expression"])
compressed="".join(re.findall(r'"([A-Za-z0-9+/=]{200,})"',expr("Customers")))
def canonical(data):
    return data.replace(b"\r\n",b"\n")
embedded=zlib.decompress(base64.b64decode(compressed),-15)
assert canonical(embedded)==canonical(csv_path.read_bytes())
assert canonical(embedded)==canonical(embedded.replace(b"\n",b"\r\n"))

assert "Table.SelectRows(Customers, each [Flag] = 1)" in expr("Queue")

assert "Table.FirstN(Customers, 500)" in expr("Calls")
directory=root/"powerbi/Retention.Report/definition/pages"
order=read(directory/"pages.json")["pageOrder"]
assert len(order)==4
for key, expected in zip(order,[[],["Calls"],["Customers"],["Customers"]*4]):
    page=directory/key
    bindings=[]
    boxes=[]
    for file in (page/"visuals").glob("*/visual.json"):
        item=read(file)
        pos=item["position"]
        x,y,w,h=[pos[n] for n in ("x","y","width","height")]
        assert 0<=x<x+w<=1280 and 0<=y<y+h<=720
        assert all(x+w<=a or a+c<=x or y+h<=b or b+d<=y for a,b,c,d in boxes)
        boxes.append((x,y,w,h))
        vis=item["visual"]
        if vis["visualType"]=="tableEx":
            refs=vis["query"]["queryState"]["Values"]["projections"]
            entity=refs[0]["queryRef"].split(".",1)[0]
            bindings.append(entity)
            for ref in refs:
                name,col=ref["queryRef"].split(".",1)
                assert name==entity and col in {c["name"] for k in ("columns","measures") for c in tables[name].get(k,[])}
                if entity in ("Calls","Queue"):
                    assert col not in ("Left","Hit","Flag")
    assert bindings==expected
print("Verified embedded data, page bounds, table bindings and selection queries.")

for source, dimension, value, expected in [
    (rows[:500],"Internet","DSL",(9,7,9,7)),
    (rows[:500],"Support","Yes",(8,4,8,4)),
    (rows,"Contract","One year",(1473,166,122,29)),
    (rows,"Price","≤35",(1735,189,198,81))]:
    selected=[r for r in source if r[dimension]==value]
    assert (len(selected),*(sum(int(r[k]) for r in selected) for k in ["Left","Flag","Hit"]))==expected
assert next(c for c in tables["Customers"]["columns"] if c["name"]=="Price")["sortByColumn"]=="BandOrder"
for key in order:
    for path in (directory/key/"visuals").glob("*/visual.json"):
        vis=read(path)["visual"]
        for role in vis.get("query",{}).get("queryState",{}).values():
            for item in role["projections"]:
                name,col=item["queryRef"].split(".",1)
                assert col in {c["name"] for k in ["columns","measures"] for c in tables[name].get(k,[])}
print("Verified filter benchmarks, price sort key and visual references.")

model_ids={r["Customer"] for r in rows[:500]}
rule_ids={r["customerID"] for r in first(fibre)}
overlap=list(csv.reader((root/"results/overlap.csv").open(encoding="utf8")))[1:]
for i,(label,group,n,left) in enumerate([
    ("Both",model_ids & rule_ids,287,240),("Model only",model_ids-rule_ids,213,151),
    ("Fibre rule only",rule_ids-model_ids,213,139)]):
    assert len(group)==n and sum(actual[k] for k in group)==left
    assert overlap[i]==[label,str(n),str(left)]
for contract,total,caught in [("Month-to-month",1655,1450),("One year",166,29),("Two year",48,0)]:
    subset=[r for r in rows if r["Contract"]==contract]
    assert sum(int(r["Left"]) for r in subset)==total
    assert sum(int(r["Hit"]) for r in subset)==caught
print("Verified list overlap and coverage by contract.")


for t in tables.values():
    for measure in t.get("measures",[]):
        for entity, column in re.findall(r"([A-Za-z]+)\[([^\]]+)\]",measure["expression"]):
            assert column in {c["name"] for c in tables[entity]["columns"]}, (entity,column)
print("Checked all qualified measure references.")
