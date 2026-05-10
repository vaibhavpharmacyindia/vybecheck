"""
VybeCheck: Flask Application
Decode Your Sound's Viral DNA
"""

import json
import logging
import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from analyzer import ViralityAnalyzer

# Load .env (optional, for local dev)
env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_FILE_SIZE_MB", 50)) * 1024 * 1024

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
MAX_ANALYSES = int(os.environ.get("MAX_ANALYSES_PER_WEEK", 3))
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "static", "uploads")
DB_PATH = os.path.join(os.path.dirname(__file__), "vybecheck.db")

ALLOWED_EXTENSIONS = {"mp3", "wav", "flac", "ogg", "m4a", "aac"}
MAGIC_BYTES = {
    b"\xff\xfb": "mp3", b"\xff\xf3": "mp3", b"\xff\xf2": "mp3",
    b"ID3": "mp3", b"RIFF": "wav", b"fLaC": "flac", b"OggS": "ogg",
}

DEV_MODE = not GOOGLE_CLIENT_ID or "your_google_client_id" in GOOGLE_CLIENT_ID

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vybecheck")
analyzer = ViralityAnalyzer()
os.makedirs(UPLOAD_DIR, exist_ok=True)


# -- Database --

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.execute(
        """CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            google_id TEXT UNIQUE,
            email TEXT,
            name TEXT,
            picture TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS analyses (
            id TEXT PRIMARY KEY,
            user_id INTEGER,
            session_token TEXT,
            filename TEXT,
            virality_score INTEGER,
            results_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )"""
    )
    db.commit()
    db.close()


# -- Auth Helpers --

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return decorated


def get_analyses_this_week(user_id):
    db = get_db()
    week_ago = (datetime.utcnow() - timedelta(days=7)).isoformat()
    row = db.execute(
        "SELECT COUNT(*) as cnt FROM analyses WHERE user_id = ? AND created_at > ?",
        (user_id, week_ago),
    ).fetchone()
    return row["cnt"] if row else 0


def get_session_token():
    """Get or create a persistent session token for anonymous users."""
    if "_session_token" not in session:
        session["_session_token"] = secrets.token_hex(16)
    return session["_session_token"]


def generate_csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(32)
    return session["_csrf_token"]


def validate_csrf_token():
    token = request.form.get("_csrf_token") or request.headers.get("X-CSRF-Token")
    if not token or token != session.get("_csrf_token"):
        return False
    return True


def validate_audio_file(file_bytes, filename):
    """Validate that the uploaded file is actually an audio file."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"File type '.{ext}' is not allowed. Use: {', '.join(ALLOWED_EXTENSIONS)}"
    header = file_bytes[:4]
    is_valid = False
    for magic, _ in MAGIC_BYTES.items():
        if header[: len(magic)] == magic:
            is_valid = True
            break
    if not is_valid and ext in ("m4a", "aac"):
        if file_bytes[4:8] == b"ftyp":
            is_valid = True
    if not is_valid:
        return False, "File does not appear to be a valid audio file."
    return True, "OK"


def run_analysis(file):
    """Shared analysis logic for both public and authenticated uploads."""
    file_bytes = file.read()
    file.seek(0)

    if len(file_bytes) < 100:
        return None, "File is too small to be a valid audio file"

    is_valid, msg = validate_audio_file(file_bytes, file.filename)
    if not is_valid:
        return None, msg

    ext = file.filename.rsplit(".", 1)[-1].lower()
    safe_name = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(UPLOAD_DIR, safe_name)

    try:
        file.save(filepath)
        logger.info(f"Analyzing: {file.filename}")
        results = analyzer.analyze(filepath)
        results["original_filename"] = file.filename
        return results, None
    except Exception as e:
        logger.error(f"Analysis error: {e}")
        return None, "Failed to analyze the audio file. Please try a different file."
    finally:
        if os.path.exists(filepath):
            os.remove(filepath)


# -- Template Context --

app.jinja_env.globals["csrf_token"] = generate_csrf_token


@app.context_processor
def inject_globals():
    return {
        "dev_mode": DEV_MODE,
        "google_client_id": GOOGLE_CLIENT_ID,
    }


# -- Routes --

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/upload-public", methods=["POST"])
def upload_public():
    """Handle audio upload without sign-in. Shows a preview report."""
    if not validate_csrf_token():
        return jsonify({"error": "Invalid request"}), 403

    # Simple rate limit for anonymous users (max 5 per session)
    anon_count = session.get("_anon_uploads", 0)
    if anon_count >= 5:
        return jsonify({"error": "Too many uploads. Please sign in to continue."}), 429
    session["_anon_uploads"] = anon_count + 1

    file = request.files.get("audio")
    if not file or file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    results, error = run_analysis(file)
    if error:
        return jsonify({"error": error}), 400

    # Store analysis without user_id (anonymous)
    analysis_id = uuid.uuid4().hex[:12]
    session_token = get_session_token()
    db = get_db()
    db.execute(
        "INSERT INTO analyses (id, user_id, session_token, filename, virality_score, results_json) VALUES (?, NULL, ?, ?, ?, ?)",
        (analysis_id, session_token, file.filename, results["virality_score"], json.dumps(results)),
    )
    db.commit()

    # Store pending analysis for post-signin redirect
    session["pending_analysis"] = analysis_id

    return jsonify({"success": True, "analysis_id": analysis_id})


@app.route("/preview/<analysis_id>")
def preview(analysis_id):
    """Show a preview of the analysis. Full report requires sign-in."""
    db = get_db()
    session_token = get_session_token()

    # Allow access if user owns via session_token or user_id
    row = db.execute(
        "SELECT * FROM analyses WHERE id = ? AND (session_token = ? OR user_id IS NOT NULL)",
        (analysis_id, session_token),
    ).fetchone()

    if not row:
        return redirect(url_for("index"))

    results = json.loads(row["results_json"])
    is_signed_in = "user_id" in session
    return render_template("preview.html", results=results, analysis_id=analysis_id, is_signed_in=is_signed_in)


@app.route("/auth/google", methods=["POST"])
def auth_google():
    """Verify Google OAuth token and create session."""
    if DEV_MODE:
        name = request.form.get("name", "").strip()
        if not name:
            return jsonify({"error": "Name is required"}), 400

        email = name.lower().replace(" ", ".") + "@dev.vybecheck"
        google_id = "dev_" + secrets.token_hex(8)

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            db.execute(
                "INSERT INTO users (google_id, email, name, picture) VALUES (?, ?, ?, ?)",
                (google_id, email, name, ""),
            )
            db.commit()
            user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        session["user_picture"] = user["picture"] or ""

        # Transfer any pending anonymous analyses to this user
        pending = session.get("pending_analysis")
        token = session.get("_session_token")
        if pending:
            db.execute("UPDATE analyses SET user_id = ?, session_token = NULL WHERE id = ?", (user["id"], pending))
            db.commit()
        elif token:
            db.execute("UPDATE analyses SET user_id = ?, session_token = NULL WHERE session_token = ? AND user_id IS NULL", (user["id"], token))
            db.commit()

        redirect_to = f"/analysis/{pending}" if pending else "/dashboard"
        session.pop("pending_analysis", None)
        return jsonify({"success": True, "redirect": redirect_to})

    # Production: verify Google token
    credential = request.form.get("credential")
    if not credential:
        return jsonify({"error": "Missing credential"}), 400

    try:
        from google.auth.transport.requests import Request as GoogleRequest
        from google.oauth2 import id_token

        idinfo = id_token.verify_oauth2_token(credential, GoogleRequest(), GOOGLE_CLIENT_ID)
        google_id = idinfo["sub"]
        email = idinfo.get("email", "")
        name = idinfo.get("name", "")
        picture = idinfo.get("picture", "")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE google_id = ?", (google_id,)).fetchone()
        if not user:
            db.execute(
                "INSERT INTO users (google_id, email, name, picture) VALUES (?, ?, ?, ?)",
                (google_id, email, name, picture),
            )
            db.commit()
            user = db.execute("SELECT * FROM users WHERE google_id = ?", (google_id,)).fetchone()
        else:
            db.execute("UPDATE users SET name = ?, picture = ? WHERE google_id = ?", (name, picture, google_id))
            db.commit()

        session["user_id"] = user["id"]
        session["user_name"] = name
        session["user_email"] = email
        session["user_picture"] = picture

        # Transfer pending analyses
        pending = session.get("pending_analysis")
        token = session.get("_session_token")
        if pending:
            db.execute("UPDATE analyses SET user_id = ?, session_token = NULL WHERE id = ?", (user["id"], pending))
            db.commit()
        elif token:
            db.execute("UPDATE analyses SET user_id = ?, session_token = NULL WHERE session_token = ? AND user_id IS NULL", (user["id"], token))
            db.commit()

        redirect_to = f"/analysis/{pending}" if pending else "/dashboard"
        session.pop("pending_analysis", None)
        return jsonify({"success": True, "redirect": redirect_to})

    except Exception as e:
        logger.error(f"Google auth error: {e}")
        return jsonify({"error": "Authentication failed"}), 401


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    analyses = db.execute(
        "SELECT * FROM analyses WHERE user_id = ? ORDER BY created_at DESC",
        (session["user_id"],),
    ).fetchall()
    used = get_analyses_this_week(session["user_id"])
    remaining = max(0, MAX_ANALYSES - used)
    return render_template("dashboard.html", analyses=analyses, remaining=remaining, max_analyses=MAX_ANALYSES)


@app.route("/upload", methods=["POST"])
@login_required
def upload():
    """Handle audio file upload for signed-in users."""
    if not validate_csrf_token():
        return jsonify({"error": "Invalid request"}), 403

    used = get_analyses_this_week(session["user_id"])
    if used >= MAX_ANALYSES:
        return jsonify({"error": f"Weekly limit reached ({MAX_ANALYSES} per week). Try again next week!"}), 429

    file = request.files.get("audio")
    if not file or file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    results, error = run_analysis(file)
    if error:
        return jsonify({"error": error}), 400

    analysis_id = uuid.uuid4().hex[:12]
    db = get_db()
    db.execute(
        "INSERT INTO analyses (id, user_id, filename, virality_score, results_json) VALUES (?, ?, ?, ?, ?)",
        (analysis_id, session["user_id"], file.filename, results["virality_score"], json.dumps(results)),
    )
    db.commit()
    return jsonify({"success": True, "analysis_id": analysis_id})


@app.route("/analysis/<analysis_id>")
@login_required
def analysis(analysis_id):
    db = get_db()
    row = db.execute(
        "SELECT * FROM analyses WHERE id = ? AND user_id = ?",
        (analysis_id, session["user_id"]),
    ).fetchone()
    if not row:
        flash("Analysis not found.", "error")
        return redirect(url_for("dashboard"))
    results = json.loads(row["results_json"])
    return render_template("analysis.html", results=results, analysis_id=analysis_id)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": f"File too large. Max size is {os.environ.get('MAX_FILE_SIZE_MB', 50)}MB."}), 413


@app.errorhandler(404)
def not_found(e):
    return render_template("index.html"), 404


# Initialize database on import (works with gunicorn too)
init_db()

if __name__ == "__main__":
    if DEV_MODE:
        logger.warning("Running in DEV MODE. Google OAuth is disabled.")
        logger.warning("Set GOOGLE_CLIENT_ID in .env for production.")
    logger.info("VybeCheck is running at http://localhost:5000")
    app.run(debug=True, port=5000)
