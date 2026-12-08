"""
Export trained HistGradientBoosting Risk & Demand models (including preprocessing)
into lightweight gzip-compressed JSON artifacts so serverless runtimes (Vercel)
can run exact inference without bundling scikit-learn or scipy.
"""

from __future__ import annotations

import gzip
import json
import math
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


def _export_trees(predictors) -> list[list[dict]]:
    trees = []
    for stage in predictors:
        p = stage[0]
        nodes = []
        for n in p.nodes:
            nodes.append(
                {
                    "v": float(n["value"]),
                    "f": int(n["feature_idx"]),
                    "t": float(n["num_threshold"]),
                    "m": int(n["missing_go_to_left"]),
                    "l": int(n["left"]),
                    "r": int(n["right"]),
                    "leaf": int(n["is_leaf"]),
                }
            )
        trees.append(nodes)
    return trees


def _eval_trees(trees: list[list[dict]], baseline: float, row_vals: list[float | None]) -> float:
    total = baseline
    for nodes in trees:
        idx = 0
        while True:
            node = nodes[idx]
            if node["leaf"]:
                total += node["v"]
                break
            val = row_vals[node["f"]]
            if val is None or (isinstance(val, float) and math.isnan(val)):
                idx = node["l"] if node["m"] else node["r"]
            elif val <= node["t"]:
                idx = node["l"]
            else:
                idx = node["r"]
    return total


def main():
    # 1. Export Risk Model
    risk_dir = ROOT / "models" / "risk"
    rm = joblib.load(risk_dir / "hist_gradient_boosting_risk_model.joblib")
    imp = joblib.load(risk_dir / "risk_imputer.joblib")
    fmaps = joblib.load(risk_dir / "risk_frequency_maps.joblib")

    risk_payload = {
        "baseline": float(rm._baseline_prediction[0][0]),
        "imputer_medians": [float(x) for x in imp.statistics_],
        "frequency_maps": {k: {str(kk): float(vv) for kk, vv in v.items()} for k, v in fmaps.items()},
        "trees": _export_trees(rm._predictors),
    }
    risk_out = risk_dir / "risk_model_light.json.gz"
    with gzip.open(risk_out, "wt", encoding="utf-8") as f:
        json.dump(risk_payload, f)
    print(f"Saved {risk_out} ({risk_out.stat().st_size / 1024:.1f} KB)")

    # Verify Risk equivalence against RiskAgent
    import sys
    sys.path.insert(0, str(ROOT))
    from agents.risk_agent import RiskAgent

    ra = RiskAgent()
    df = pd.read_csv(ROOT / "data/processed/dataco/dataco_vercel_sample.csv", encoding="latin1").head(25)
    max_risk_diff = 0.0
    for _, row in df.iterrows():
        od = row.to_dict()
        sk_prob = ra.predict_risk(od)["risk_probability"]
        X_row = ra.prepare_input(od)[0].tolist()
        raw_logit = _eval_trees(risk_payload["trees"], risk_payload["baseline"], X_row)
        lt_prob = 1.0 / (1.0 + math.exp(-raw_logit))
        max_risk_diff = max(max_risk_diff, abs(sk_prob - lt_prob))
    print(f"Max Risk probability diff vs sklearn: {max_risk_diff:.3e}")
    assert max_risk_diff < 1e-9

    # 2. Export Demand Model
    demand_dir = ROOT / "models" / "demand"
    dm = joblib.load(demand_dir / "hist_gradient_boosting_demand.joblib")
    pre = dm.named_steps["preprocessor"]
    hgb = dm.named_steps["model"]
    ohe_cats = [int(x) for x in pre.named_transformers_["categorical"].categories_[0].tolist()]
    num_features = list(pre.transformers_[1][2])

    demand_payload = {
        "baseline": float(hgb._baseline_prediction[0][0]),
        "ohe_product_card_ids": ohe_cats,
        "numeric_features": num_features,
        "trees": _export_trees(hgb._predictors),
    }
    demand_out = demand_dir / "demand_model_light.json.gz"
    with gzip.open(demand_out, "wt", encoding="utf-8") as f:
        json.dump(demand_payload, f)
    print(f"Saved {demand_out} ({demand_out.stat().st_size / 1024:.1f} KB)")

    # Verify Demand equivalence against sklearn pipeline
    fdf = pd.read_csv(ROOT / "data/processed/dataco/demand_features_compact.csv").head(25)
    max_dem_diff = 0.0
    for i in range(len(fdf)):
        sub = fdf.iloc[i : i + 1]
        sk_pred = float(dm.predict(sub)[0])
        pcid = int(sub["Product Card Id"].iloc[0])
        vec = [1.0 if c == pcid else 0.0 for c in ohe_cats] + [float(sub[nf].iloc[0]) for nf in num_features]
        lt_pred = _eval_trees(demand_payload["trees"], demand_payload["baseline"], vec)
        max_dem_diff = max(max_dem_diff, abs(sk_pred - lt_pred))
    print(f"Max Demand prediction diff vs sklearn: {max_dem_diff:.3e}")
    assert max_dem_diff < 1e-9


if __name__ == "__main__":
    main()
