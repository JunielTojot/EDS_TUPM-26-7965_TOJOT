import os
from pathlib import Path
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user

from analysis.pipeline import run_outlier_pipeline
from analysis.visuals import generate_visuals
from forms import AnalyticsFilterForm, LoginForm, RegisterForm
from models import TelemetryAuditLog, User, db

BASE_DIR = Path(__file__).resolve().parent


def _resolve_data_path() -> Path:
    candidates = [
        BASE_DIR / "data" / "smart_manufacturing_dataset.csv",
        BASE_DIR / "smart_manufacturing_dataset.csv",
    ]
    for path in candidates:
        if path.exists():
            return path

    data_dir = BASE_DIR / "data"
    if data_dir.exists():
        csv_files = sorted(data_dir.glob("*.csv"))
        if csv_files:
            return csv_files[0]

    return candidates[0]


DATA_PATH = _resolve_data_path()
PLOTS_DIR = BASE_DIR / "static" / "plots"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{BASE_DIR / 'ind04_analytics.db'}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)

_ANALYSIS_CACHE: dict = {}


@login_manager.user_loader
def load_user(user_id: str):
    return User.query.get(int(user_id))


def _plots_exist(plot_map: dict) -> bool:
    for rel_path in plot_map.values():
        candidate = BASE_DIR / "static" / rel_path
        if not candidate.exists():
            return False
    return True


def get_cached_analysis() -> dict:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATA_PATH}")

    mtime = DATA_PATH.stat().st_mtime
    cached = _ANALYSIS_CACHE.get("bundle")

    if cached is not None and cached.get("mtime") == mtime and _plots_exist(cached.get("plots", {})):
        return cached["data"]

    pipeline_data = run_outlier_pipeline(DATA_PATH)
    plot_map = generate_visuals(
        pipeline_data["df_clean"],
        pipeline_data["summary_df"],
        PLOTS_DIR,
    )

    bundle_data = {
        **pipeline_data,
        "plots": plot_map,
    }
    _ANALYSIS_CACHE["bundle"] = {
        "mtime": mtime,
        "data": bundle_data,
    }
    return bundle_data


def seed_default_user() -> None:
    if User.query.filter_by(username="analyst").first() is None:
        user = User(username="analyst", role="engineer")
        user.set_password("ind04pass")
        db.session.add(user)
        db.session.commit()


with app.app_context():
    db.create_all()
    seed_default_user()


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data.strip()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Signed in successfully.", "success")
            next_page = request.args.get("next")
            return redirect(next_page or url_for("home"))
        flash("Invalid username or password.", "danger")

    return render_template("login.html", form=form)


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    form = RegisterForm()
    if form.validate_on_submit():
        clean_username = form.username.data.strip()
        existing = User.query.filter_by(username=clean_username).first()
        if existing:
            flash("That username is already taken.", "danger")
            return render_template("register.html", form=form)

        user = User(username=clean_username, role="analyst")
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Account created. Welcome to IND-04.", "success")
        return redirect(url_for("home"))

    return render_template("register.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("login"))


@app.route("/home")
@login_required
def home():
    data = get_cached_analysis()
    return render_template(
        "home.html",
        raw_rows=data["raw_rows"],
        clean_rows=data["clean_rows"],
        mode_counts=data["mode_counts"],
        total_outliers=data["total_outliers"],
        overall_outlier_pct=data["overall_outlier_pct"],
    )


@app.route("/analytics", methods=["GET", "POST"])
@login_required
def analytics():
    data = get_cached_analysis()
    form = AnalyticsFilterForm()

    selected_mode = "ALL"
    selected_metric = "ALL"

    if request.method == "POST":
        if form.validate_on_submit():
            selected_mode = form.operation_mode.data
            selected_metric = form.metric.data
        else:
            flash("Filter selection was not valid. Showing all rows.", "danger")

    filtered_rows = data["summary_rows"]
    if selected_mode != "ALL":
        filtered_rows = [r for r in filtered_rows if r["operation_mode"] == selected_mode]
    if selected_metric != "ALL":
        filtered_rows = [r for r in filtered_rows if r["metric"] == selected_metric]

    if request.method == "POST" and form.validate_on_submit():
        flagged_sum = sum(r["outliers"] for r in filtered_rows)
        audit = TelemetryAuditLog(
            user_id=current_user.id,
            operation_mode=selected_mode,
            metric=selected_metric,
            flagged_outliers=flagged_sum,
        )
        db.session.add(audit)
        db.session.commit()

    return render_template(
        "analytics.html",
        form=form,
        rows=filtered_rows,
        plots=data["plots"],
        selected_mode=selected_mode,
        selected_metric=selected_metric,
    )


@app.route("/students")
@login_required
def students():
    return render_template("students.html")


@app.route("/about")
@login_required
def about():
    return render_template("about.html")


@app.route("/contact")
@login_required
def contact():
    return render_template("contact.html")


if __name__ == "__main__":
    app.run(debug=True)