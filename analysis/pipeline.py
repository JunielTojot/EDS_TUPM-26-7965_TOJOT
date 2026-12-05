from pathlib import Path
import json
import numpy as np
import pandas as pd


class ProcessOutlierPipeline:
    def __init__(self, csv_path: str, output_dir: str = "outputs"):
        self.csv_path = Path(csv_path)
        self.output_dir = Path(output_dir)
        self.tables_dir = self.output_dir / "tables"
        self.tables_dir.mkdir(parents=True, exist_ok=True)
        self.raw_df = pd.DataFrame()
        self.clean_df = pd.DataFrame()
        self.filtered_df = pd.DataFrame()

    def load_and_clean(self) -> pd.DataFrame:
        if not self.csv_path.exists():
            raise FileNotFoundError(f"Dataset not found: {self.csv_path}")

        df = pd.read_csv(self.csv_path)
        self.raw_df = df.copy()
        df = df.drop_duplicates().copy()

        # Auto-detect numeric columns and coerce cleanly
        for col in df.columns:
            if df[col].dtype == object:
                converted = pd.to_numeric(df[col], errors="coerce")
                # Keep numeric if most non-null strings convert cleanly
                if converted.notna().sum() > 0.8 * df[col].notna().sum():
                    df[col] = converted

        self.clean_df = df
        return self.clean_df

    def filter_and_compare(
        self,
        group_col: str | None = None,
        groups: list[str] | None = None,
        filter_col: str | None = None,
        filter_values: list[str] | None = None,
        min_val: float | None = None,
        max_val: float | None = None,
        range_col: str | None = None,
    ) -> tuple[pd.DataFrame, str | None]:
        df = self.clean_df.copy()

        if filter_col and filter_values and filter_col in df.columns:
            df = df[df[filter_col].astype(str).isin([str(v) for v in filter_values])]

        if range_col and range_col in df.columns:
            s = pd.to_numeric(df[range_col], errors="coerce")
            if min_val is not None:
                df = df[s >= min_val]
            if max_val is not None:
                df = df[s <= max_val]

        # Pick first categorical/group column if not specified
        if group_col is None:
            candidates = [
                c for c in df.columns
                if df[c].dtype == object and 2 <= df[c].nunique(dropna=True) <= 25
            ]
            group_col = candidates[0] if candidates else None

        if group_col and group_col in df.columns:
            if groups:
                df = df[df[group_col].astype(str).isin([str(g) for g in groups])]

        self.filtered_df = df.copy()
        return self.filtered_df, group_col

    @staticmethod
    def iqr_summary(series: pd.Series) -> dict:
        s = pd.to_numeric(series, errors="coerce").dropna()
        n = int(s.shape[0])
        if n == 0:
            return {
                "count": 0, "mean": np.nan, "median": np.nan, "std": np.nan,
                "var": np.nan, "q1": np.nan, "q3": np.nan, "iqr": np.nan,
                "lower_fence": np.nan, "upper_fence": np.nan,
                "outlier_count": 0, "outlier_pct": 0.0, "skew": np.nan,
            }

        q1 = float(np.percentile(s, 25))
        q3 = float(np.percentile(s, 75))
        iqr = q3 - q1
        lower_fence = q1 - 1.5 * iqr
        upper_fence = q3 + 1.5 * iqr
        outliers = s[(s < lower_fence) | (s > upper_fence)]
        ddof = 1 if n > 1 else 0

        return {
            "count": n,
            "mean": float(s.mean()),
            "median": float(s.median()),
            "std": float(s.std(ddof=ddof)),
            "var": float(s.var(ddof=ddof)),
            "q1": q1,
            "q3": q3,
            "iqr": float(iqr),
            "lower_fence": float(lower_fence),
            "upper_fence": float(upper_fence),
            "outlier_count": int(outliers.shape[0]),
            "outlier_pct": float((outliers.shape[0] / n) * 100.0),
            "skew": float(s.skew()) if n > 2 else 0.0,
        }

    def run(
        self,
        metrics: list[str] | None = None,
        group_col: str | None = None,
        groups: list[str] | None = None,
    ) -> dict:
        self.load_and_clean()
        df, active_group_col = self.filter_and_compare(group_col=group_col, groups=groups)

        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        selected_metrics = [m for m in (metrics or numeric_cols[:4]) if m in numeric_cols]

        rows = []
        if active_group_col and active_group_col in df.columns:
            for grp_val, grp_df in df.groupby(active_group_col, dropna=True):
                for col in selected_metrics:
                    stats = self.iqr_summary(grp_df[col])
                    stats["group"] = str(grp_val)
                    stats["metric"] = col
                    rows.append(stats)
        else:
            for col in selected_metrics:
                stats = self.iqr_summary(df[col])
                stats["group"] = "All Records"
                stats["metric"] = col
                rows.append(stats)

        summary_df = pd.DataFrame(rows)
        summary_csv = self.tables_dir / "ind04_iqr_summary.csv"
        summary_df.to_csv(summary_csv, index=False)

        overview = {
            "topic_id": "IND-04",
            "student_id": "TUPM-26-7965",
            "raw_rows": int(self.raw_df.shape[0]),
            "clean_rows": int(self.clean_df.shape[0]),
            "filtered_rows": int(df.shape[0]),
            "group_col": active_group_col,
            "metrics": selected_metrics,
            "total_outliers": int(summary_df["outlier_count"].sum()) if not summary_df.empty else 0,
        }
        overview_json = self.tables_dir / "ind04_overview.json"
        overview_json.write_text(json.dumps(overview, indent=2), encoding="utf-8")

        return {
            "overview": overview,
            "summary_df": summary_df,
            "filtered_df": df,
        }


if __name__ == "__main__":
    data_files = sorted(Path("data").glob("*.csv"))
    if not data_files:
        raise SystemExit("Place a Kaggle CSV file inside data/ before running analysis/pipeline.py")
    pipeline = ProcessOutlierPipeline(csv_path=str(data_files[0]))
    result = pipeline.run()
    print("IND-04 Overview:", result["overview"])
    print(result["summary_df"].head(12).to_string(index=False))
