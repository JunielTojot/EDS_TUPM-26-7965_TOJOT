from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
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


def _pick_metric_column(df: pd.DataFrame) -> str:
    for col in METRICS:
        if col in df.columns:
            return col
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if not numeric_cols:
        raise ValueError("No numeric telemetry columns found for visualization.")
    return numeric_cols[0]


def _plot_boxplot(df_clean: pd.DataFrame, plots_dir: Path) -> str:
    filename = "ind04_boxplot.png"
    out_path = plots_dir / filename

    metric_col = _pick_metric_column(df_clean)
    groups = []
    labels = []

    if "operation_mode" in df_clean.columns:
        for mode, grp in df_clean.groupby("operation_mode", dropna=False):
            series = pd.to_numeric(grp[metric_col], errors="coerce").dropna()
            if not series.empty:
                groups.append(series.to_numpy())
                labels.append(str(mode))

    if not groups:
        series = pd.to_numeric(df_clean[metric_col], errors="coerce").dropna()
        groups = [series.to_numpy()]
        labels = [metric_col]

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=130)
    try:
        ax.boxplot(groups, tick_labels=labels, patch_artist=True)
    except TypeError:
        ax.boxplot(groups, labels=labels, patch_artist=True)

    ax.set_title(f"IND-04 {metric_col} Distribution by Operation Mode")
    ax.set_ylabel(metric_col)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    plt.xticks(rotation=15, ha="right")
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return f"plots/{filename}"


def _plot_outlier_counts(summary_df: pd.DataFrame, plots_dir: Path) -> str:
    filename = "ind04_outlier_counts.png"
    out_path = plots_dir / filename

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=130)
    if not summary_df.empty and "outliers" in summary_df.columns:
        if "operation_mode" in summary_df.columns and "metric" in summary_df.columns:
            grouped = summary_df.groupby("operation_mode", dropna=False)["outliers"].sum()
            ax.bar(grouped.index.astype(str), grouped.to_numpy())
            ax.set_xlabel("Operation Mode")
        elif "metric" in summary_df.columns:
            grouped = summary_df.groupby("metric", dropna=False)["outliers"].sum()
            ax.bar(grouped.index.astype(str), grouped.to_numpy())
            ax.set_xlabel("Metric")
            plt.xticks(rotation=20, ha="right")
        else:
            ax.bar(range(len(summary_df)), summary_df["outliers"].to_numpy())
            ax.set_xlabel("Group Index")
        ax.set_ylabel("Flagged Outliers (1.5 × IQR)")
    else:
        ax.text(0.5, 0.5, "No outlier summary rows available", ha="center", va="center")

    ax.set_title("IND-04 Flagged Outlier Counts")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return f"plots/{filename}"


def _plot_convergence(df_clean: pd.DataFrame, plots_dir: Path) -> str:
    filename = "ind04_convergence.gif"
    out_path = plots_dir / filename

    metric_col = _pick_metric_column(df_clean)
    values = pd.to_numeric(df_clean[metric_col], errors="coerce").dropna().to_numpy()
    if len(values) == 0:
        values = np.array([0.0])

    sample = values[: min(len(values), 300)]
    running_mean = np.cumsum(sample) / np.arange(1, len(sample) + 1)
    steps = np.linspace(1, len(sample), num=min(24, len(sample)), dtype=int)

    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=110)
    ax.set_xlim(1, len(sample))
    y_min, y_max = float(np.min(running_mean)), float(np.max(running_mean))
    pad = max((y_max - y_min) * 0.15, 1e-3)
    ax.set_ylim(y_min - pad, y_max + pad)
    ax.set_title(f"Cumulative Mean Convergence — {metric_col}")
    ax.set_xlabel("Sample Window")
    ax.set_ylabel("Running Mean")
    ax.grid(True, linestyle="--", alpha=0.35)

    (line,) = ax.plot([], [], lw=2)

    def update(frame_idx):
        end = int(steps[frame_idx])
        line.set_data(np.arange(1, end + 1), running_mean[:end])
        return (line,)

    anim = FuncAnimation(fig, update, frames=len(steps), interval=80, blit=True)
    anim.save(out_path, writer=PillowWriter(fps=12))
    plt.close(fig)
    return f"plots/{filename}"


def generate_visuals(df_clean: pd.DataFrame, summary_df: pd.DataFrame, plots_dir: Path) -> dict:
    plots_dir = Path(plots_dir)
    plots_dir.mkdir(parents=True, exist_ok=True)

    boxplot_rel = _plot_boxplot(df_clean, plots_dir)
    counts_rel = _plot_outlier_counts(summary_df, plots_dir)
    convergence_rel = _plot_convergence(df_clean, plots_dir)

    return {
        "boxplot": boxplot_rel,
        "counts": counts_rel,
        "outlier_counts": counts_rel,
        "convergence": convergence_rel,
    }