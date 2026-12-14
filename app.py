import os, re, sqlite3, uuid
from datetime import datetime, date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_from_directory
from werkzeug.utils import secure_filename

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

try:
    from PIL import Image
    import pytesseract
except ImportError:
    Image = None
    pytesseract = None

try:
    from deep_translator import GoogleTranslator
except ImportError:
    GoogleTranslator = None

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", os.path.join(BASE_DIR, "uploads"))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "health_connect.db"))
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}
LANGUAGES = {
    "English": "en", "Kannada": "kn", "Hindi": "hi",
    "Telugu": "te", "Tamil": "ta", "Malayalam": "ml"
}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024
os.makedirs(UPLOAD_DIR, exist_ok=True)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL, original_name TEXT,
            extracted_text TEXT, summary TEXT, language TEXT,
            created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL, value REAL NOT NULL,
            second_value REAL, unit TEXT, notes TEXT,
            recorded_at TEXT NOT NULL
        )""")

def allowed_file(name):
    return "." in name and name.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text(path):
    ext = path.rsplit(".", 1)[1].lower()
    if ext == "pdf":
        if not pdfplumber:
            return "PDF extraction unavailable. Install dependencies from requirements.txt."
        chunks = []
        try:
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    chunks.append(page.extract_text() or "")
        except Exception as exc:
            return f"Could not read PDF: {exc}"
        return "\n".join(chunks).strip()
    if ext in {"png", "jpg", "jpeg"}:
        if not (Image and pytesseract):
            return "Image OCR unavailable. Install Tesseract OCR and Python dependencies."
        try:
            return pytesseract.image_to_string(Image.open(path))
        except Exception as exc:
            return f"Could not read image: {exc}"
    return ""

def extract_measurements(text):
    t = text.lower().replace(",", "")
    found = []
    # BP formats: BP 120/80, blood pressure: 120/80
    bp = re.search(r"(?:blood pressure|bp)\s*[:\-]?\s*(\d{2,3})\s*/\s*(\d{2,3})", t)
    if bp:
        found.append(("Blood Pressure", float(bp.group(1)), float(bp.group(2)), "mmHg"))
    # Glucose formats
    glucose = re.search(r"(?:fasting blood sugar|fasting glucose|blood sugar|glucose|fbs|rbs)\s*[:\-]?\s*(\d{2,3}(?:\.\d+)?)\s*(?:mg/?dl)?", t)
    if glucose:
        found.append(("Blood Sugar", float(glucose.group(1)), None, "mg/dL"))
    return found

def measurement_status(kind, value, second=None):
    if kind == "Blood Pressure":
        if value >= 180 or (second is not None and second >= 120):
            return "Very high – seek urgent medical assessment"
        if value >= 140 or (second is not None and second >= 90):
            return "High"
        if value < 90 or (second is not None and second < 60):
            return "Low"
        return "Within common adult reference range"
    if kind == "Blood Sugar":
        if value < 70:
            return "Low"
        if value >= 200:
            return "High – interpretation depends on test type and timing"
        if value >= 126:
            return "High if this is a fasting reading; confirm with a clinician"
        return "Interpret using fasting/random status and clinician guidance"
    return "Needs clinician interpretation"

def make_summary(text):
    measurements = extract_measurements(text)
    if not text.strip():
        return ("No readable text was extracted. Try a clearer image or text-based PDF, "
                "or enter readings manually. This tool does not diagnose conditions.")
    if not measurements:
        return ("The report text was extracted, but no supported BP or blood-sugar reading "
                "was confidently identified. Please check the report and enter values manually. "
                "This tool does not diagnose conditions.")
    lines = ["Report reading overview:"]
    for kind, v1, v2, unit in measurements:
        if kind == "Blood Pressure":
            lines.append(f"{kind}: {int(v1)}/{int(v2)} {unit} — {measurement_status(kind, v1, v2)}.")
        else:
            lines.append(f"{kind}: {v1:g} {unit} — {measurement_status(kind, v1)}.")
    lines.append("Reference guidance is general only. Results depend on age, symptoms, test type, "
                 "timing, medicines and the laboratory's reference range. Consult a qualified health professional.")
    return "\n".join(lines)

def translate_text(text, language):
    code = LANGUAGES.get(language, "en")
    if code == "en":
        return text
    if GoogleTranslator is None:
        return text + "\n\n[Translation package unavailable. Install requirements.txt and ensure internet access.]"
    try:
        # Translate in chunks to avoid service length limits.
        chunks = [text[i:i+4000] for i in range(0, len(text), 4000)]
        return "\n".join(GoogleTranslator(source="auto", target=code).translate(c) for c in chunks)
    except Exception:
        return text + "\n\n[Translation could not be completed. Please try again later.]"

@app.route("/")
def index():
    with db() as con:
        readings = con.execute("SELECT * FROM readings ORDER BY recorded_at DESC LIMIT 6").fetchall()
        reports = con.execute("SELECT * FROM reports ORDER BY created_at DESC LIMIT 5").fetchall()
    return render_template("index.html", readings=readings, reports=reports)

@app.route("/upload", methods=["POST"])
def upload():
    f = request.files.get("report")
    language = request.form.get("language", "English")
    if not f or not f.filename:
        flash("Choose a report file first.", "error")
        return redirect(url_for("index"))
    if not allowed_file(f.filename):
        flash("Allowed formats: PDF, PNG, JPG and JPEG.", "error")
        return redirect(url_for("index"))
    original = secure_filename(f.filename)
    ext = original.rsplit(".", 1)[1].lower()
    stored = f"{uuid.uuid4().hex}.{ext}"
    path = os.path.join(UPLOAD_DIR, stored)
    f.save(path)
    extracted = extract_text(path)
    summary = make_summary(extracted)
    translated = translate_text(summary, language)
    with db() as con:
        cur = con.execute(
            "INSERT INTO reports(filename, original_name, extracted_text, summary, language, created_at) VALUES(?,?,?,?,?,?)",
            (stored, original, extracted, translated, language, datetime.now().isoformat(timespec="seconds"))
        )
        report_id = cur.lastrowid
        # Save recognized readings for tracking.
        for kind, v1, v2, unit in extract_measurements(extracted):
            con.execute("INSERT INTO readings(kind,value,second_value,unit,notes,recorded_at) VALUES(?,?,?,?,?,?)",
                        (kind, v1, v2, unit, f"Imported from {original}", datetime.now().isoformat(timespec="seconds")))
    return redirect(url_for("report_detail", report_id=report_id))

@app.route("/report/<int:report_id>")
def report_detail(report_id):
    with db() as con:
        report = con.execute("SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()
    if not report:
        flash("Report not found.", "error")
        return redirect(url_for("index"))
    return render_template("report.html", report=report, languages=LANGUAGES.keys())

@app.route("/report/<int:report_id>/translate", methods=["POST"])
def report_translate(report_id):
    language = request.form.get("language", "English")
    with db() as con:
        report = con.execute("SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()
        if not report:
            flash("Report not found.", "error")
            return redirect(url_for("index"))
        translated = translate_text(make_summary(report["extracted_text"] or ""), language)
        con.execute("UPDATE reports SET summary=?, language=? WHERE id=?", (translated, language, report_id))
    return redirect(url_for("report_detail", report_id=report_id))

@app.route("/add-reading", methods=["POST"])
def add_reading():
    kind = request.form.get("kind")
    try:
        value = float(request.form.get("value", ""))
        second_raw = request.form.get("second_value", "").strip()
        second = float(second_raw) if second_raw else None
    except ValueError:
        flash("Enter valid numeric readings.", "error")
        return redirect(url_for("index"))
    if kind not in {"Blood Pressure", "Blood Sugar"} or value <= 0 or (second is not None and second <= 0):
        flash("Please enter a valid reading.", "error")
        return redirect(url_for("index"))
    if kind == "Blood Pressure" and second is None:
        flash("Enter both systolic and diastolic BP values.", "error")
        return redirect(url_for("index"))
    unit = "mmHg" if kind == "Blood Pressure" else "mg/dL"
    recorded = request.form.get("recorded_at") or datetime.now().strftime("%Y-%m-%dT%H:%M")
    with db() as con:
        con.execute("INSERT INTO readings(kind,value,second_value,unit,notes,recorded_at) VALUES(?,?,?,?,?,?)",
                    (kind, value, second, unit, request.form.get("notes",""), recorded))
    flash("Reading saved.", "success")
    return redirect(url_for("index"))

@app.route("/history")
def history():
    with db() as con:
        reports = con.execute("SELECT * FROM reports ORDER BY created_at DESC").fetchall()
        readings = con.execute("SELECT * FROM readings ORDER BY recorded_at DESC").fetchall()
    return render_template("history.html", reports=reports, readings=readings)

@app.route("/api/readings")
def readings_api():
    kind = request.args.get("kind", "Blood Pressure")
    with db() as con:
        rows = con.execute("SELECT * FROM readings WHERE kind=? ORDER BY recorded_at ASC", (kind,)).fetchall()
    return jsonify([{
        "date": r["recorded_at"][:10],
        "value": r["value"],
        "second": r["second_value"],
        "unit": r["unit"],
        "status": measurement_status(kind, r["value"], r["second_value"])
    } for r in rows])

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    # Uploaded files are served only from this application's upload directory.
    return send_from_directory(UPLOAD_DIR, filename, as_attachment=True)

@app.errorhandler(413)
def too_large(_):
    flash("File is too large. Maximum upload size is 12 MB.", "error")
    return redirect(url_for("index"))

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
