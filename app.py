import os
from pathlib import Path
from flask import Flask, render_template, redirect, url_for, flash, request, send_from_directory
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User
from forms import RegisterForm, LoginForm
from analysis.pipeline import ProcessOutlierPipeline
from analysis.visuals import generate_visuals

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-local-ind04-secret-key")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///ind04_analytics.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True

IND04_METRICS = [
    "Temperature_C",
    "Vibration_mm_s",
    "Pressure_bar",
    "Energy_Consumption_kWh",
    "Machine_Speed_RPM",
    "Throughput_units_hr",
]
IND04_GROUP_COL = "Operation_Mode"

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id: str):
    if not user_id or not str(user_id).isdigit():
        return None
    return db.session.get(User, int(user_id))


def get_data_file() -> Path | None:
    preferred = Path("data") / "smart_manufacturing_dataset.csv"
    if preferred.exists():
        return preferred
    files = sorted(Path("data").glob("*.csv"))
    return files[0] if files else None


def run_ind04_analysis() -> dict:
    csv_file = get_data_file()
    if not csv_file:
        return {
            "error": "No CSV dataset found in data/. Place smart_manufacturing_dataset.csv inside data/ and refresh.",
            "overview": None,
            "records": [],
        }

    pipeline = ProcessOutlierPipeline(csv_path=str(csv_file))
    pipeline.load_and_clean()
    available_metrics = [m for m in IND04_METRICS if m in pipeline.clean_df.columns]
    group_col = IND04_GROUP_COL if IND04_GROUP_COL in pipeline.clean_df.columns else None

    res = pipeline.run(
        metrics=available_metrics or None,
        group_col=group_col,
    )
    generate_visuals(str(csv_file))

    summary_df = res["summary_df"]
    records = summary_df.round(4).to_dict(orient="records") if not summary_df.empty else []

    return {
        "error": None,
        "overview": res["overview"],
        "records": records,
    }


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    return redirect(url_for("login"))


@app.route("/home")
@login_required
def home():
    data = run_ind04_analysis()
    return render_template("home.html", **data)


@app.route("/dashboard")
@login_required
def dashboard():
    data = run_ind04_analysis()
    return render_template("dashboard.html", **data)


@app.route("/analytics")
@login_required
def analytics():
    data = run_ind04_analysis()
    return render_template("analytics.html", **data)


@app.route("/students")
@login_required
def students():
    return render_template("students.html")


@app.route("/about")
@login_required
def about():
    return render_template("about.html")


@app.route("/contact", methods=["GET", "POST"])
@login_required
def contact():
    if request.method == "POST":
        note_name = request.form.get("name", "").strip()
        note_msg = request.form.get("message", "").strip()
        if note_msg:
            flash(f"Note saved{f' from {note_name}' if note_name else ''}: {note_msg}")
        else:
            flash("Please enter a note before saving.")
        return redirect(url_for("contact"))
    return render_template("contact.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        student_id = form.student_id.data.strip()
        if User.query.filter_by(username=username).first():
            flash("Username already exists.")
            return render_template("register.html", form=form)
        user = User(username=username, student_id=student_id)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash("Account created. Please sign in.")
        return redirect(url_for("login"))
    elif request.method == "POST" and form.errors:
        for field_errors in form.errors.values():
            for err in field_errors:
                flash(err)
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        password = form.password.data
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user, remember=True)
            next_page = request.args.get("next")
            if next_page and next_page.startswith("/"):
                return redirect(next_page)
            return redirect(url_for("home"))
        flash("Invalid username or password.")
    elif request.method == "POST" and form.errors:
        for field_errors in form.errors.values():
            for err in field_errors:
                flash(err)
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/outputs/<path:filename>")
@login_required
def serve_outputs(filename: str):
    return send_from_directory("outputs", filename)


with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)