"""Rebuild the retention review from the source file. Python 3.12."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (roc_auc_score, average_precision_score, brier_score_loss,
                             confusion_matrix, precision_score, recall_score)

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data/raw/WA_Fn-UseC_-Telco-Customer-Churn.csv"
OUT = ROOT / "results"
SEED = 42
TARGET = .80
# Fixed before fitting. Leave out IDs, demographics and the redundant lifetime total.
FEATURES = ["tenure", "MonthlyCharges", "Contract", "InternetService", "TechSupport",
            "OnlineSecurity", "OnlineBackup", "DeviceProtection", "MultipleLines",
            "PaperlessBilling", "PaymentMethod", "PhoneService", "StreamingTV", "StreamingMovies"]


def read():
    df = pd.read_csv(SOURCE)
    assert df.customerID.is_unique and df.customerID.notna().all()
    assert set(df.Churn) == {"Yes", "No"} and not df[FEATURES].isna().any().any()
    missing = pd.to_numeric(df.TotalCharges, errors="coerce").isna()
    assert df.loc[missing, "tenure"].eq(0).all()
    return df


def model(key):
    prep = ColumnTransformer([
        ("numeric", StandardScaler(), FEATURES[:2]),
        ("categorical", OneHotEncoder(handle_unknown="ignore"), FEATURES[2:])])
    if key == "forest":
        classifier = RandomForestClassifier(n_estimators=150, min_samples_leaf=5,
                                            random_state=SEED, n_jobs=1)
    else:
        classifier = LogisticRegression(C=float(key), max_iter=2000, random_state=SEED)
    return make_pipeline(prep, classifier)


def metrics(y, p, flag):
    tn, fp, fn, tp = confusion_matrix(y, flag).ravel().tolist()
    return dict(tn=tn, fp=fp, fn=fn, tp=tp, precision=precision_score(y, flag),
                recall=recall_score(y, flag), roc_auc=roc_auc_score(y, p),
                average_precision=average_precision_score(y, p), brier=brier_score_loss(y, p))


def choose(y, scores):
    # Illustrative service objective. Search on inner validation customers only.
    options = []
    for key, p in scores.items():
        for cut in range(0, 81):
            flag = p >= cut / 100
            tp = int(y[flag].sum())
            recall = tp / y.sum()
            if recall >= TARGET:
                options.append((tp / flag.sum(), recall, key, cut / 100))
    return max(options)


def run():
    df = read()
    OUT.mkdir(exist_ok=True)
    x, y = df[FEATURES], df.Churn.eq("Yes").astype(int).to_numpy()
    probs = np.full(len(y), np.nan)
    folds = np.zeros(len(y), dtype=int)
    cuts = np.zeros(len(y))
    audit = []
    candidates = ["0.05", "0.2", "1", "forest"]
    for fold, (train, test) in enumerate(StratifiedKFold(
            5, shuffle=True, random_state=SEED).split(x, y), 1):
        fit, val = train_test_split(train, test_size=.25, random_state=SEED+fold,
                                    stratify=y[train])
        assert not (set(test) & set(train) or set(fit) & set(val))
        scores = {k: model(k).fit(x.iloc[fit], y[fit]).predict_proba(x.iloc[val])[:, 1]
                  for k in candidates}
        precision, recall, winner, cut = choose(y[val], scores)
        fitted = model(winner).fit(x.iloc[train], y[train])
        probs[test] = fitted.predict_proba(x.iloc[test])[:, 1]
        assert (folds[test] == 0).all()
        folds[test], cuts[test] = fold, cut
        audit.append(dict(fold=fold, train=len(train), validation=len(val), test=len(test),
                          winner=winner, cutoff=cut, validation_precision=precision,
                          validation_recall=recall,
                          validation_auc={k: roc_auc_score(y[val], p) for k, p in scores.items()}))
        print(fold, winner, cut, flush=True)
    assert np.isfinite(probs).all() and (folds > 0).all()
    flag = probs >= cuts
    out = df[["customerID","Contract","InternetService","TechSupport","PaymentMethod",
              "tenure","MonthlyCharges"]].copy()
    out.columns = ["Customer","Contract","Internet","Support","Payment","Months","MonthlyCharge"]
    out["Tenure"] = pd.cut(out.Months, [-1,12,24,48,60,np.inf],
                            labels=["00–12","13–24","25–48","49–60","61+"])
    out["Price"] = pd.cut(out.MonthlyCharge, [-1,35,70,100,np.inf],
                           labels=["≤35",">35–70",">70–100",">100"])
    out["Left"], out["Score"], out["Cutoff"], out["Fold"] = y, probs, cuts, folds
    out["Flag"] = flag.astype(int)
    out["Hit"] = out.Left * out.Flag
    out = out.sort_values(["Score", "Customer"], ascending=[False, True])
    out.to_csv(OUT / "customers.csv", index=False, lineterminator="\n")
    report = dict(rows=len(y), left=int(y.sum()), flagged=int(flag.sum()),
                  baseline_brier=float(y.mean()*(1-y.mean())), folds=audit,
                  **metrics(y, probs, flag))
    for name in ["Contract", "Internet", "Support", "Payment", "Tenure", "Price"]:
        out.groupby(name, observed=True).agg(customers=("Left","size"), left=("Left","sum"),
            churn=("Left","mean"), flagged=("Flag","sum")).to_csv(OUT / (name+".csv"), lineterminator="\n")
    out.groupby(pd.cut(out.Score, np.linspace(0, 1, 11), include_lowest=True),
                observed=True).agg(customers=("Left","size"), mean_score=("Score","mean"),
                                   churn=("Left","mean")).to_csv(OUT / "calibration.csv", lineterminator="\n")
    (OUT / "metrics.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
    print({k:v for k,v in report.items() if k != "folds"})


if __name__ == "__main__":
    run()
