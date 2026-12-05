# IND-04: Process Outlier Detection (`TUPM-26-7965`)

Flask web application and modular Python analysis pipeline for detecting process outliers using the $1.5 \times \text{IQR}$ fence rule on manufacturing sensor and operational data (`smart_manufacturing_dataset.csv`).

## Project Structure

- `app.py` — Flask routes, authentication flow, and cached analysis runner
- `models.py` — SQLAlchemy `User` model (`ind04_analytics.db`)
- `forms.py` — Flask-WTF login and registration forms
- `analysis/pipeline.py` — Data cleaning, grouping by `Operation_Mode`, and $1.5 \times \text{IQR}$ outlier metrics
- `analysis/visuals.py` — Static charts and cumulative mean convergence GIF generator
- `templates/` — HTML templates (`base.html`, `home.html`, `analytics.html`, `students.html`, `about.html`, `contact.html`, `login.html`, `register.html`)
- `data/smart_manufacturing_dataset.csv` — Input manufacturing dataset (10,000 records, 14 columns)
- `outputs/` — Generated summary tables, PNG plots, and GIF animations

## Setup & Run

1. Place `smart_manufacturing_dataset.csv` inside `data/`.
2. Install dependencies:
   ```powershell
   pip install flask flask-login flask-wtf flask-sqlalchemy pandas numpy matplotlib pillow
   