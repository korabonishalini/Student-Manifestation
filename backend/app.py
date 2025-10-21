#Python backend
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, g
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import os

app = Flask(__name__)
app.secret_key = os.urandom(24)

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)),'student_manifestation.db')

def get_db():
    if 'db' not in g:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db
# <-- close_db() here
@app.teardown_appcontext
def close_db(exception):
    db =g.pop('db',None)
    if db is not None:
        db.close()

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        name TEXT,
        role TEXT,
        goals_requirements TEXT,
        achievements TEXT,
        extracurricular TEXT
    )''')
    cur.execute('''
    CREATE TABLE IF NOT EXISTS goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT,
        type TEXT,    -- 'short' or 'long'
        description TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')
    cur.execute('''
    CREATE TABLE IF NOT EXISTS planner_steps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        step_text TEXT NOT NULL,
        done INTEGER DEFAULT 0,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')
    conn.commit()
    conn.close()
with app.app_context():
    init_db()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def splash():
    return render_template('splash.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = cur.fetchone()
        if not user:
            flash('Invalid username.', 'error')
            return redirect(url_for('login'))
        if not check_password_hash(user['password_hash'], password):
            flash('Invalid password.', 'error')
            return redirect(url_for('login'))
        # successful login
        session['user_id'] = user['id']
        session['username'] = user['username']
        flash('Logged in successfully.', 'success')
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        if not username or not password:
            flash('Enter username and password', 'error')
            return redirect(url_for('signup'))
        password_hash = generate_password_hash(password)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)",
                        (username, password_hash))
            conn.commit()
            user_id = cur.lastrowid
            session['user_id'] = user_id
            session['username'] = username
            flash('Account created. Please complete your profile.', 'success')
            return redirect(url_for('profile'))
        except sqlite3.IntegrityError:
            flash('Username already exists.', 'error')
            return redirect(url_for('signup'))
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

# PROFILE: first-time prompt if empty
@app.route('/profile', methods=['GET','POST'])
@login_required
def profile():
    user_id = session['user_id']
    conn = get_db()
    cur = conn.cursor()
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        role = request.form.get('role','').strip()
        goals_req = request.form.get('goals_requirements','').strip()
        achievements = request.form.get('achievements','').strip()
        extracurricular = request.form.get('extracurricular','').strip()
        cur.execute('''UPDATE users SET name=?, role=?, goals_requirements=?, achievements=?, extracurricular=? WHERE id=?''',
                    (name, role, goals_req, achievements, extracurricular, user_id))
        conn.commit()
        flash('Profile saved.', 'success')
        conn.close()
        return redirect(url_for('dashboard'))
    cur.execute('SELECT * FROM users WHERE id=?', (user_id,))
    user = cur.fetchone()
    return render_template('profile.html', user=user)

# GOALS
@app.route('/goals', methods=['GET','POST'])
@login_required
def goals():
    uid = session['user_id']
    conn = get_db()
    cur = conn.cursor()
    if request.method == 'POST':
        title = request.form.get('title','').strip()
        gtype = request.form.get('type','short')
        desc = request.form.get('description','').strip()
        if title:
            cur.execute("INSERT INTO goals (user_id, title, type, description) VALUES (?, ?, ?, ?)",
                        (uid, title, gtype, desc))
            conn.commit()
            flash('Goal added.', 'success')
        return redirect(url_for('goals'))
    cur.execute("SELECT * FROM goals WHERE user_id=? ORDER BY id DESC", (uid,))
    rows = cur.fetchall()
    return render_template('goals.html', goals=rows)

@app.route('/goals/delete/<int:gid>', methods=['POST'])
@login_required
def delete_goal(gid):
    uid = session['user_id']
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM goals WHERE id=? AND user_id=?", (gid, uid))
    conn.commit()
    conn.close()
    flash('Goal removed.', 'info')
    return redirect(url_for('goals'))

# PLANNER: steps tied to user
@app.route('/planner', methods=['GET','POST'])
@login_required
def planner():
    uid = session['user_id']
    conn = get_db()
    cur = conn.cursor()
    if request.method == 'POST':
        # could be adding a step
        if request.form.get('action') == 'add_step':
            text = request.form.get('step_text','').strip()
            if text:
                cur.execute("INSERT INTO planner_steps (user_id, step_text) VALUES (?, ?)", (uid, text))
                conn.commit()
        # toggling done via ajax (handled below route)
        return redirect(url_for('planner'))
    cur.execute("SELECT * FROM planner_steps WHERE user_id=? ORDER BY id", (uid,))
    steps = cur.fetchall()
    return render_template('planner.html', steps=steps)

@app.route('/planner/toggle/<int:step_id>', methods=['POST'])
@login_required
def planner_toggle(step_id):
    uid = session['user_id']
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT done FROM planner_steps WHERE id=? AND user_id=?", (step_id, uid))
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({'success': False}), 404
    newv = 0 if row['done'] else 1
    cur.execute("UPDATE planner_steps SET done=? WHERE id=? AND user_id=?", (newv, step_id, uid))
    conn.commit()
    return jsonify({'success': True, 'done': bool(newv)})

# CAREER STREAMS (static-ish view with structured data)
@app.route('/careers')
@login_required
def careers():
    # A small structured dataset for demonstration. Expand as needed.
    streams = {
        'After 10th': {
            'Intermediate': ['Science (PCM) → Engineering / Medical', 'Commerce → BCom / CA foundation', 'Arts → BA / Diploma courses'],
            'Diploma': ['Polytechnic Diploma → Lateral entry to engineering or technician jobs', 'Industrial trades'],
            'ITI': ['Electrician, Fitter, Plumber → Technical jobs & apprenticeships']
        },
        'After 12th': {
            'Science (PCM)': ['Engineering (B.Tech/B.E.)', 'Pure Sciences'],
            'Science (PCB)': ['MBBS / BDS / Allied health'],
            'Commerce': ['BCom / BBA / CA / CS'],
            'Arts': ['BA / Journalism / Design']
        },
        'After Graduation': {
            'B.Tech/B.Sc/BCom/BA': ['M.Tech / MSc / MBA / Jobs (IT, Finance, Teaching)']
        }
    }
    return render_template('careers.html', streams=streams)

# small helper: ensure profile exists
@app.context_processor
def inject_user():
    uid = session.get('user_id')
    if not uid:
        return dict(current_user=None)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, username, name, role FROM users WHERE id=?", (uid,))
    u = cur.fetchone()
    return dict(current_user=u)
if __name__ == '__main__':
  app.run(debug=True)