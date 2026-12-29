"""Hybrid anomaly detection using Isolation Forest and seasonal Z-score baselines."""

from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import IsolationForest

MODEL_VERSION = "isolation_forest_v1.0"


def detect_anomalies(
    observations: List[Dict[str, Any]],
    rainfall_records: List[Dict[str, Any]],
    contamination: float = 0.14,
) -> List[Dict[str, Any]]:
    """Run Isolation Forest + seasonal baseline Z-score check across water-spread history.

    Returns one result dict per observation with transparent feature contributions.
    """
    if len(observations) < 6:
        return []

    ordered = sorted(observations, key=lambda x: x["observation_date"])
    rain_map = {r["observation_date"][:7]: r for r in rainfall_records}

    areas = np.array([float(o["water_area_km2"]) for o in ordered], dtype=np.float64)
    months = [int(o["observation_date"][5:7]) for o in ordered]

    # Monthly seasonal medians/stds
    month_medians: Dict[int, float] = {}
    month_stds: Dict[int, float] = {}
    global_std = float(np.std(areas)) if float(np.std(areas)) > 1e-4 else 1.0
    for m in set(months):
        vals = [float(o["water_area_km2"]) for o, mm in zip(ordered, months) if mm == m]
        month_medians[m] = float(np.median(vals))
        std_m = float(np.std(vals))
        month_stds[m] = std_m if std_m > global_std * 0.15 else global_std * 0.35

    features = []
    seasonal_devs = []
    z_scores = []
    rain_anoms = []
    mom_changes = []

    for i, obs in enumerate(ordered):
        area = float(obs["water_area_km2"])
        m = months[i]
        med = month_medians[m]
        std_m = month_stds[m]
        dev_pct = ((area - med) / med * 100.0) if med > 0 else 0.0
        z = (area - med) / std_m
        prev_area = float(ordered[i - 1]["water_area_km2"]) if i > 0 else area
        mom_pct = ((area - prev_area) / prev_area * 100.0) if prev_area > 0 else 0.0

        r = rain_map.get(obs["observation_date"][:7])
        if r and float(r.get("seasonal_normal_mm", 0)) > 0:
            rain_anom = (float(r["rainfall_mm"]) - float(r["seasonal_normal_mm"])) / float(r["seasonal_normal_mm"]) * 100.0
        else:
            rain_anom = 0.0

        features.append([dev_pct, z, mom_pct, rain_anom])
        seasonal_devs.append(dev_pct)
        z_scores.append(z)
        rain_anoms.append(rain_anom)
        mom_changes.append(mom_pct)

    X = np.array(features, dtype=np.float64)
    # Standardize features so Isolation Forest treats scales consistently
    col_means = X.mean(axis=0)
    col_stds = np.where(X.std(axis=0) > 1e-6, X.std(axis=0), 1.0)
    X_std = (X - col_means) / col_stds

    model = IsolationForest(
        n_estimators=120,
        contamination=min(max(contamination, 0.05), 0.35),
        random_state=42,
    )
    preds = model.fit_predict(X_std)  # -1 = anomaly, 1 = normal
    raw_scores = -model.score_samples(X_std)  # higher = more anomalous

    results: List[Dict[str, Any]] = []
    for i, obs in enumerate(ordered):
        z = float(z_scores[i])
        dev = float(seasonal_devs[i])
        rain_a = float(rain_anoms[i])
        mom = float(mom_changes[i])
        if_flag = preds[i] == -1
        stat_flag = abs(z) >= 1.65 or dev <= -22.0
        is_anom = bool(if_flag or stat_flag)
        score = round(float(np.clip(raw_scores[i], 0.0, 1.0)), 4)

        if is_anom and (dev <= -22.0 or abs(z) >= 2.2):
            severity = "high"
        elif is_anom and (abs(dev) >= 12.0 or abs(z) >= 1.5):
            severity = "moderate"
        else:
            severity = "low"

        reasons = []
        if dev <= -15.0:
            reasons.append(f"water spread {dev:.1f}% below same-month reference")
        elif dev >= 20.0:
            reasons.append(f"water spread {dev:.1f}% above same-month reference")
        if abs(mom) >= 18.0:
            reasons.append(f"rapid month-on-month shift ({mom:+.1f}%)")
        if rain_a < -25.0:
            reasons.append(f"coinciding rainfall deficit ({rain_a:+.1f}%)")
        elif rain_a > 30.0:
            reasons.append(f"above-normal rainfall ({rain_a:+.1f}%)")
        if not reasons:
            reasons.append("within expected seasonal envelope")

        # Transparent normalized contribution weights (heuristic attribution, not causal proof)
        abs_z = abs(float(X_std[i][1]))
        abs_dev = abs(float(X_std[i][0]))
        abs_mom = abs(float(X_std[i][2]))
        abs_rain = abs(float(X_std[i][3]))
        total_attr = max(abs_z + abs_dev + abs_mom + abs_rain, 1e-6)

        results.append(
            {
                "observation_date": obs["observation_date"],
                "is_anomaly": is_anom,
                "anomaly_score": score,
                "seasonal_z_score": round(z, 3),
                "seasonal_deviation_pct": round(dev, 2),
                "severity": severity,
                "reason": "; ".join(reasons).capitalize() + ".",
                "feature_contributions": {
                    "seasonal_deviation": round(abs_dev / total_attr, 3),
                    "seasonal_z_score": round(abs_z / total_attr, 3),
                    "month_on_month_shift": round(abs_mom / total_attr, 3),
                    "rainfall_anomaly": round(abs_rain / total_attr, 3),
                },
                "model_version": MODEL_VERSION,
            }
        )

    return results
