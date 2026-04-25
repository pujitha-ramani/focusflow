from flask import Flask, request, jsonify, render_template, session, redirect, url_for
import sqlite3
import hashlib
import os
import json
from datetime import datetime, date
from functools import wraps

app = Flask(__name__)
app.secret_key = os.urandom(24)

DB_PATH = os.path.join(os.path.dirname(__file__), 'database.db')


# ─── Database Setup ────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            username    TEXT    UNIQUE NOT NULL,
            email       TEXT    UNIQUE NOT NULL,
            password    TEXT    NOT NULL,
            created_at  TEXT    DEFAULT (datetime('now')),
            language    TEXT    DEFAULT 'en',
            streak      INTEGER DEFAULT 0,
            last_study  TEXT
        );

        CREATE TABLE IF NOT EXISTS sessions (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id    TEXT    NOT NULL,
            user_id       INTEGER NOT NULL,
            date          TEXT    NOT NULL,
            study_time    INTEGER DEFAULT 0,
            distractions  INTEGER DEFAULT 0,
            focus_score   REAL    DEFAULT 0,
            started_at    TEXT,
            ended_at      TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS active_sessions (
            session_id   TEXT PRIMARY KEY,
            user_id      INTEGER NOT NULL,
            started_at   TEXT    NOT NULL,
            distractions INTEGER DEFAULT 0
        );
    """)
    conn.commit()
    conn.close()


init_db()


# ─── Helpers ───────────────────────────────────────────────────────────────────

def hash_password(pw):
    return hashlib.sha256(pw.encode()).hexdigest()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


def update_streak(user_id, conn):
    c = conn.cursor()
    user = c.execute("SELECT last_study, streak FROM users WHERE id=?", (user_id,)).fetchone()
    today = date.today().isoformat()
    if user:
        last = user['last_study']
        streak = user['streak'] or 0
        if last == today:
            return streak
        yesterday = (date.today().replace(day=date.today().day - 1)).isoformat()
        if last == yesterday:
            streak += 1
        else:
            streak = 1
        c.execute("UPDATE users SET streak=?, last_study=? WHERE id=?", (streak, today, user_id))
        conn.commit()
        return streak
    return 0


# ─── Auth Routes ───────────────────────────────────────────────────────────────

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username', '').strip()
    email    = data.get('email', '').strip()
    password = data.get('password', '')

    if not all([username, email, password]):
        return jsonify({'error': 'All fields required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
            (username, email, hash_password(password))
        )
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        session['user_id']  = user['id']
        session['username'] = user['username']
        return jsonify({'message': 'Registered successfully', 'username': username}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Username or email already exists'}), 409
    finally:
        conn.close()


@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    email    = data.get('email', '').strip()
    password = data.get('password', '')

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE email=? AND password=?",
        (email, hash_password(password))
    ).fetchone()
    conn.close()

    if not user:
        return jsonify({'error': 'Invalid credentials'}), 401

    session['user_id']  = user['id']
    session['username'] = user['username']
    return jsonify({
        'message': 'Login successful',
        'username': user['username'],
        'streak':   user['streak'],
        'language': user['language']
    })


@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out'})


@app.route('/api/me', methods=['GET'])
@login_required
def me():
    conn = get_db()
    user = conn.execute("SELECT id, username, email, streak, language, last_study FROM users WHERE id=?",
                        (session['user_id'],)).fetchone()
    conn.close()
    if user:
        return jsonify(dict(user))
    return jsonify({'error': 'User not found'}), 404


@app.route('/api/settings', methods=['POST'])
@login_required
def update_settings():
    data = request.json
    language = data.get('language', 'en')
    conn = get_db()
    conn.execute("UPDATE users SET language=? WHERE id=?", (language, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Settings updated'})


# ─── Session Routes ────────────────────────────────────────────────────────────

@app.route('/api/start-session', methods=['POST'])
@login_required
def start_session():
    import uuid
    sid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    conn = get_db()
    # Clear any existing active session for this user
    conn.execute("DELETE FROM active_sessions WHERE user_id=?", (session['user_id'],))
    conn.execute(
        "INSERT INTO active_sessions (session_id, user_id, started_at, distractions) VALUES (?, ?, ?, 0)",
        (sid, session['user_id'], now)
    )
    conn.commit()
    conn.close()

    return jsonify({'session_id': sid, 'started_at': now})


@app.route('/api/distraction', methods=['POST'])
@login_required
def add_distraction():
    data = request.json
    sid  = data.get('session_id')

    conn = get_db()
    active = conn.execute(
        "SELECT * FROM active_sessions WHERE session_id=? AND user_id=?",
        (sid, session['user_id'])
    ).fetchone()

    if not active:
        conn.close()
        return jsonify({'error': 'No active session'}), 404

    conn.execute(
        "UPDATE active_sessions SET distractions = distractions + 1 WHERE session_id=?", (sid,)
    )
    conn.commit()
    count = conn.execute(
        "SELECT distractions FROM active_sessions WHERE session_id=?", (sid,)
    ).fetchone()['distractions']
    conn.close()

    return jsonify({'distractions': count})


@app.route('/api/end-session', methods=['POST'])
@login_required
def end_session():
    data         = request.json
    sid          = data.get('session_id')
    study_time   = int(data.get('study_time', 0))      # seconds
    distractions = int(data.get('distractions', 0))
    focus_score  = float(data.get('focus_score', 0))

    conn = get_db()
    active = conn.execute(
        "SELECT * FROM active_sessions WHERE session_id=? AND user_id=?",
        (sid, session['user_id'])
    ).fetchone()

    if not active:
        conn.close()
        return jsonify({'error': 'Session not found'}), 404

    now   = datetime.utcnow().isoformat()
    today = date.today().isoformat()

    conn.execute(
        """INSERT INTO sessions (session_id, user_id, date, study_time, distractions, focus_score, started_at, ended_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (sid, session['user_id'], today, study_time, distractions, round(focus_score, 1),
         active['started_at'], now)
    )
    conn.execute("DELETE FROM active_sessions WHERE session_id=?", (sid,))

    streak = update_streak(session['user_id'], conn)
    conn.close()

    return jsonify({
        'message':      'Session saved',
        'study_time':   study_time,
        'distractions': distractions,
        'focus_score':  round(focus_score, 1),
        'streak':       streak
    })


@app.route('/api/sessions', methods=['GET'])
@login_required
def get_sessions():
    limit = request.args.get('limit', 30, type=int)
    conn  = get_db()
    rows  = conn.execute(
        """SELECT * FROM sessions WHERE user_id=?
           ORDER BY ended_at DESC LIMIT ?""",
        (session['user_id'], limit)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/analytics', methods=['GET'])
@login_required
def analytics():
    conn = get_db()
    # Last 7 days aggregated
    rows = conn.execute(
        """SELECT date,
                  SUM(study_time)   AS total_study,
                  SUM(distractions) AS total_distractions,
                  AVG(focus_score)  AS avg_focus
           FROM sessions
           WHERE user_id=?
           GROUP BY date
           ORDER BY date DESC
           LIMIT 7""",
        (session['user_id'],)
    ).fetchall()

    total_sessions = conn.execute(
        "SELECT COUNT(*) AS c FROM sessions WHERE user_id=?", (session['user_id'],)
    ).fetchone()['c']

    total_time = conn.execute(
        "SELECT COALESCE(SUM(study_time),0) AS t FROM sessions WHERE user_id=?",
        (session['user_id'],)
    ).fetchone()['t']

    avg_focus = conn.execute(
        "SELECT COALESCE(AVG(focus_score),0) AS f FROM sessions WHERE user_id=?",
        (session['user_id'],)
    ).fetchone()['f']

    user = conn.execute(
        "SELECT streak FROM users WHERE id=?", (session['user_id'],)
    ).fetchone()
    conn.close()

    return jsonify({
        'daily':           [dict(r) for r in rows],
        'total_sessions':  total_sessions,
        'total_time':      total_time,
        'avg_focus':       round(avg_focus, 1),
        'streak':          user['streak'] if user else 0
    })


# ─── Page Routes ───────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')


@app.route('/study')
def study():
    return render_template('study.html')


@app.route('/analytics')
def analytics_page():
    return render_template('analytics.html')


if __name__ == '__main__':
    app.run(debug=True, port=5000)
