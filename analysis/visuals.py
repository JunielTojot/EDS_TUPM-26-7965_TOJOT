from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
import numpy as np
import pandas as pd
from analysis.pipeline import ProcessOutlierPipeline


def generate_visuals(csv_path: str, output_dir: str = "outputs") -> dict:
    out_path = Path(output_dir)
    static_dir = out_path / "static"
    anim_dir = out_path / "animations"
    static_dir.mkdir(parents=True, exist_ok=True)
    anim_dir.mkdir(parents=True, exist_ok=True)

    pipeline = ProcessOutlierPipeline(csv_path=csv_path, output_dir=output_dir)
    res = pipeline.run()
    df = res["filtered_df"]
    summary_df = res["summary_df"]
    group_col = res["overview"]["group_col"]
    metrics = res["overview"]["metrics"]

    generated = {}

    if not summary_df.empty:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        pivot_out = summary_df.pivot(index="metric", columns="group", values="outlier_count").fillna(0)
        pivot_out.plot(kind="bar", ax=ax)
        ax.set_title("IND-04: 1.5xIQR Outlier Counts by Metric and Group")
        ax.set_xlabel("Process Metric")
        ax.set_ylabel("Outlier Count")
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        plt.tight_layout()
        bar_file = static_dir / "ind04_outlier_counts.png"
        plt.savefig(bar_file, dpi=150)
        plt.close(fig)
        generated["outlier_counts_png"] = str(bar_file)

    if metrics and not df.empty:
        primary_metric = metrics[0]
        fig, ax = plt.subplots(figsize=(8, 4.5))
        if group_col and group_col in df.columns:
            groups = df[group_col].astype(str).unique().tolist()[:6]
            data_series = [pd.to_numeric(df[df[group_col].astype(str) == g][primary_metric], errors="coerce").dropna() for g in groups]
            ax.boxplot(data_series, tick_labels=groups, showfliers=True)
            ax.set_xlabel(group_col)
        else:
            s = pd.to_numeric(df[primary_metric], errors="coerce").dropna()
            ax.boxplot([s], tick_labels=[primary_metric], showfliers=True)
        ax.set_title(f"IND-04: {primary_metric} Distribution & 1.5xIQR Outliers")
        ax.set_ylabel(primary_metric)
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        plt.tight_layout()
        box_file = static_dir / "ind04_boxplot.png"
        plt.savefig(box_file, dpi=150)
        plt.close(fig)
        generated["boxplot_png"] = str(box_file)

        # Cumulative mean convergence animation
        series = pd.to_numeric(df[primary_metric], errors="coerce").dropna().reset_index(drop=True)
        sample_n = min(len(series), 80)
        if sample_n > 5:
            sub = series.iloc[:sample_n]
            cum_mean = sub.expanding().mean().to_numpy()
            fig, ax = plt.subplots(figsize=(7.5, 4.0))
            ax.set_xlim(1, sample_n)
            y_min, y_max = float(cum_mean.min()), float(cum_mean.max())
            pad = max((y_max - y_min) * 0.15, 0.5)
            ax.set_ylim(y_min - pad, y_max + pad)
            ax.set_title(f"IND-04: Cumulative Mean Convergence ({primary_metric})")
            ax.set_xlabel("Sample Index")
            ax.set_ylabel(f"Cumulative Mean ({primary_metric})")
            ax.grid(True, linestyle="--", alpha=0.4)
            line, = ax.plot([], [], lw=2)
            x_vals = np.arange(1, sample_n + 1)

            def update(frame):
                line.set_data(x_vals[: frame + 1], cum_mean[: frame + 1])
                return line,

            anim = FuncAnimation(fig, update, frames=sample_n, interval=60, blit=True)
            gif_file = anim_dir / "ind04_convergence.gif"
            anim.save(gif_file, writer=PillowWriter(fps=15))
            plt.close(fig)
            generated["convergence_gif"] = str(gif_file)

    return generated


if __name__ == "__main__":
    data_files = sorted(Path("data").glob("*.csv"))
    if not data_files:
        raise SystemExit("Place a Kaggle CSV file inside data/ before running analysis/visuals.py")
    print("Generated:", generate_visuals(str(data_files[0])))
