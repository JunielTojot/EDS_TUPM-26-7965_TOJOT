from pathlib import Path
import numpy as np
import pandas as pd

METRICS = [
    "Temperature_C",
    "Vibration_mm_s",
    "Pressure_bar",
    "Energy_Consumption_kWh",
    "Machine_Speed_RPM",
    "Throughput_units_hr",
]


def run_outlier_pipeline(csv_path: str | Path) -> dict:
    path = Path(csv_path)
    df_raw = pd.read_csv(path)
    df_clean = df_raw.dropna(subset=METRICS + ["Operation_Mode"]).copy()

    mode_counts = df_clean["Operation_Mode"].value_counts().to_dict()
    rows = []
    total_outliers = 0

    for mode, group_df in df_clean.groupby("Operation_Mode"):
        for metric in METRICS:
            s = pd.to_numeric(group_df[metric], errors="coerce").dropna()
            n = int(len(s))
            q1 = float(np.percentile(s, 25))
            q3 = float(np.percentile(s, 75))
            iqr = q3 - q1
            lower_fence = q1 - 1.5 * iqr
            upper_fence = q3 + 1.5 * iqr

            is_outlier = (s < lower_fence) | (s > upper_fence)
            outliers = int(is_outlier.sum())
            total_outliers += outliers
            outlier_pct = float((outliers / n) * 100) if n > 0 else 0.0

            rows.append({
                "operation_mode": str(mode),
                "metric": metric,
                "count": n,
                "mean": round(float(s.mean()), 4),
                "median": round(float(s.median()), 4),
                "std": round(float(s.std(ddof=1)), 4),
                "iqr": round(iqr, 4),
                "lower_fence": round(lower_fence, 4),
                "upper_fence": round(upper_fence, 4),
                "skew": round(float(s.skew()), 4),
                "outliers": outliers,
                "outlier_pct": round(outlier_pct, 4),
            })

    summary_df = pd.DataFrame(rows)
    total_checks = int(len(df_clean) * len(METRICS))
    overall_outlier_pct = round((total_outliers / total_checks) * 100, 4) if total_checks else 0.0

    return {
        "raw_rows": int(len(df_raw)),
        "clean_rows": int(len(df_clean)),
        "mode_counts": mode_counts,
        "total_outliers": total_outliers,
        "overall_outlier_pct": overall_outlier_pct,
        "summary_rows": rows,
        "summary_df": summary_df,
        "df_clean": df_clean,
    }