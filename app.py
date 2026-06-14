from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3, os, re, datetime, random, string

app = Flask(__name__)
app.secret_key = 'devbuild_secret_2024'
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def get_db():
    conn = sqlite3.connect('devbuild.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT,
            bio TEXT DEFAULT '',
            skills TEXT DEFAULT '',
            avatar TEXT DEFAULT 'default.png',
            cover TEXT DEFAULT 'default_cover.png',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            tech_stack TEXT,
            github_link TEXT,
            demo_link TEXT,
            image TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_id INTEGER NOT NULL,
            UNIQUE(user_id, project_id)
        );
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS saves (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_id INTEGER NOT NULL,
            UNIQUE(user_id, project_id)
        );
        CREATE TABLE IF NOT EXISTS tech_buds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            follower_id INTEGER NOT NULL,
            following_id INTEGER NOT NULL,
            UNIQUE(follower_id, following_id)
        );
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            from_user_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            project_id INTEGER,
            is_read INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    ''')
    conn.commit()
    conn.close()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_username(username):
    return bool(re.match(r'^[a-zA-Z0-9._-]+$', username))

def suggest_usernames(username, conn):
    suggestions = []
    bases = [
        username + str(random.randint(1, 99)),
        username + '_dev',
        username + '.' + str(random.randint(10, 99)),
        'the_' + username,
        username + '_builds',
    ]
    for s in bases:
        row = conn.execute('SELECT id FROM users WHERE username=?', (s,)).fetchone()
        if not row:
            suggestions.append(s)
        if len(suggestions) == 4:
            break
    return suggestions

# ─── AUTH ROUTES ─────────────────────────────────────────────────────────────

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('home'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip()
        password = request.form['password']
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('home'))
        flash('Invalid email or password', 'error')
    return render_template('login.html')

@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == 'POST':
        email = request.form['email'].strip()
        username = request.form['username'].strip()
        full_name = request.form['full_name'].strip()
        password = request.form['password']
        if not validate_username(username):
            flash('Username can only contain letters, numbers, . _ -', 'error')
            return render_template('signup.html')
        conn = get_db()
        existing = conn.execute('SELECT id FROM users WHERE username=? OR email=?', (username, email)).fetchone()
        if existing:
            flash('Username or email already taken', 'error')
            conn.close()
            return render_template('signup.html')
        hashed = generate_password_hash(password)
        conn.execute('INSERT INTO users (username, email, password, full_name) VALUES (?,?,?,?)',
                     (username, email, hashed, full_name))
        conn.commit()
        user = conn.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        conn.close()
        session['user_id'] = user['id']
        session['username'] = user['username']
        return redirect(url_for('home'))
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─── API: Check Username ──────────────────────────────────────────────────────

@app.route('/api/check-username')
def check_username():
    username = request.args.get('username', '').strip()
    if not username:
        return jsonify({'status': 'empty'})
    if not validate_username(username):
        return jsonify({'status': 'invalid', 'message': 'Only letters, numbers, . _ - allowed'})
    conn = get_db()
    existing = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
    if existing:
        suggestions = suggest_usernames(username, conn)
        conn.close()
        return jsonify({'status': 'taken', 'suggestions': suggestions})
    conn.close()
    return jsonify({'status': 'available'})

# ─── MAIN PAGES ───────────────────────────────────────────────────────────────

@app.route('/home')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    uid = session['user_id']
    # Get projects from tech buds + own
    projects = conn.execute('''
        SELECT p.*, u.username, u.avatar, u.full_name,
               (SELECT COUNT(*) FROM likes WHERE project_id=p.id) as like_count,
               (SELECT COUNT(*) FROM comments WHERE project_id=p.id) as comment_count,
               (SELECT COUNT(*) FROM saves WHERE project_id=p.id) as save_count,
               (SELECT id FROM likes WHERE project_id=p.id AND user_id=?) as user_liked,
               (SELECT id FROM saves WHERE project_id=p.id AND user_id=?) as user_saved
        FROM projects p JOIN users u ON p.user_id=u.id
        WHERE p.user_id=? OR p.user_id IN (
            SELECT following_id FROM tech_buds WHERE follower_id=?
        )
        ORDER BY p.created_at DESC LIMIT 30
    ''', (uid, uid, uid, uid)).fetchall()
    user = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    notif_count = conn.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0', (uid,)).fetchone()[0]
    conn.close()
    return render_template('home.html', projects=projects, user=user, notif_count=notif_count)

@app.route('/explore')
def explore():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    uid = session['user_id']
    q = request.args.get('q', '').strip()
    if q:
        projects = conn.execute('''
            SELECT p.*, u.username, u.avatar, u.full_name,
                   (SELECT COUNT(*) FROM likes WHERE project_id=p.id) as like_count,
                   (SELECT COUNT(*) FROM comments WHERE project_id=p.id) as comment_count,
                   (SELECT id FROM likes WHERE project_id=p.id AND user_id=?) as user_liked,
                   (SELECT id FROM saves WHERE project_id=p.id AND user_id=?) as user_saved
            FROM projects p JOIN users u ON p.user_id=u.id
            WHERE p.title LIKE ? OR p.description LIKE ? OR p.tech_stack LIKE ?
            ORDER BY like_count DESC
        ''', (uid, uid, f'%{q}%', f'%{q}%', f'%{q}%')).fetchall()
        users = conn.execute('''
            SELECT u.*,
                   (SELECT COUNT(*) FROM tech_buds WHERE following_id=u.id) as bud_count,
                   (SELECT id FROM tech_buds WHERE follower_id=? AND following_id=u.id) as is_bud
            FROM users u
            WHERE u.username LIKE ? OR u.full_name LIKE ?
            AND u.id != ?
        ''', (uid, f'%{q}%', f'%{q}%', uid)).fetchall()
    else:
        projects = conn.execute('''
            SELECT p.*, u.username, u.avatar, u.full_name,
                   (SELECT COUNT(*) FROM likes WHERE project_id=p.id) as like_count,
                   (SELECT COUNT(*) FROM comments WHERE project_id=p.id) as comment_count,
                   (SELECT id FROM likes WHERE project_id=p.id AND user_id=?) as user_liked,
                   (SELECT id FROM saves WHERE project_id=p.id AND user_id=?) as user_saved
            FROM projects p JOIN users u ON p.user_id=u.id
            ORDER BY like_count DESC LIMIT 20
        ''', (uid, uid)).fetchall()
        users = conn.execute('''
            SELECT u.*,
                   (SELECT COUNT(*) FROM tech_buds WHERE following_id=u.id) as bud_count,
                   (SELECT id FROM tech_buds WHERE follower_id=? AND following_id=u.id) as is_bud
            FROM users u WHERE u.id != ?
            ORDER BY bud_count DESC LIMIT 10
        ''', (uid, uid)).fetchall()
    user = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    notif_count = conn.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0', (uid,)).fetchone()[0]
    conn.close()
    return render_template('explore.html', projects=projects, users=users, user=user, q=q, notif_count=notif_count)

@app.route('/upload', methods=['GET','POST'])
def upload():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form['title'].strip()
        description = request.form['description'].strip()
        tech_stack = request.form['tech_stack'].strip()
        github_link = request.form.get('github_link', '').strip()
        demo_link = request.form.get('demo_link', '').strip()
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                unique_name = str(session['user_id']) + '_' + filename
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
                image_filename = unique_name
        conn = get_db()
        conn.execute('''INSERT INTO projects (user_id, title, description, tech_stack, github_link, demo_link, image)
                        VALUES (?,?,?,?,?,?,?)''',
                     (session['user_id'], title, description, tech_stack, github_link, demo_link, image_filename))
        conn.commit()
        conn.close()
        flash('Project uploaded successfully! 🚀', 'success')
        return redirect(url_for('home'))
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id=?', (session['user_id'],)).fetchone()
    notif_count = conn.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0', (session['user_id'],)).fetchone()[0]
    conn.close()
    return render_template('upload.html', user=user, notif_count=notif_count)

@app.route('/notifications')
def notifications():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    uid = session['user_id']
    notifs = conn.execute('''
        SELECT n.*, u.username, u.avatar, u.full_name, p.title as project_title
        FROM notifications n
        JOIN users u ON n.from_user_id=u.id
        LEFT JOIN projects p ON n.project_id=p.id
        WHERE n.user_id=?
        ORDER BY n.created_at DESC LIMIT 50
    ''', (uid,)).fetchall()
    conn.execute('UPDATE notifications SET is_read=1 WHERE user_id=?', (uid,))
    conn.commit()
    user = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    conn.close()
    return render_template('notifications.html', notifs=notifs, user=user, notif_count=0)

@app.route('/profile/<username>')
def profile(username):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    uid = session['user_id']
    profile_user = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    if not profile_user:
        flash('User not found', 'error')
        return redirect(url_for('home'))
    projects = conn.execute('''
        SELECT p.*,
               (SELECT COUNT(*) FROM likes WHERE project_id=p.id) as like_count,
               (SELECT COUNT(*) FROM comments WHERE project_id=p.id) as comment_count,
               (SELECT id FROM likes WHERE project_id=p.id AND user_id=?) as user_liked,
               (SELECT id FROM saves WHERE project_id=p.id AND user_id=?) as user_saved
        FROM projects p WHERE p.user_id=?
        ORDER BY p.created_at DESC
    ''', (uid, uid, profile_user['id'])).fetchall()
    saved_projects = conn.execute('''
        SELECT p.*, u.username, u.avatar,
               (SELECT COUNT(*) FROM likes WHERE project_id=p.id) as like_count,
               (SELECT id FROM likes WHERE project_id=p.id AND user_id=?) as user_liked
        FROM saves s JOIN projects p ON s.project_id=p.id
        JOIN users u ON p.user_id=u.id
        WHERE s.user_id=?
    ''', (uid, profile_user['id'])).fetchall()
    bud_count = conn.execute('SELECT COUNT(*) FROM tech_buds WHERE following_id=?', (profile_user['id'],)).fetchone()[0]
    following_count = conn.execute('SELECT COUNT(*) FROM tech_buds WHERE follower_id=?', (profile_user['id'],)).fetchone()[0]
    is_bud = conn.execute('SELECT id FROM tech_buds WHERE follower_id=? AND following_id=?', (uid, profile_user['id'])).fetchone()
    me = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    notif_count = conn.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0', (uid,)).fetchone()[0]
    conn.close()
    return render_template('profile.html', profile_user=profile_user, projects=projects,
                           saved_projects=saved_projects, bud_count=bud_count,
                           following_count=following_count, is_bud=is_bud, user=me, notif_count=notif_count)

@app.route('/edit-profile', methods=['GET','POST'])
def edit_profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    uid = session['user_id']
    if request.method == 'POST':
        full_name = request.form['full_name'].strip()
        bio = request.form['bio'].strip()
        skills = request.form['skills'].strip()
        conn.execute('UPDATE users SET full_name=?, bio=?, skills=? WHERE id=?', (full_name, bio, skills, uid))
        conn.commit()
        flash('Profile updated! ✅', 'success')
        return redirect(url_for('profile', username=session['username']))
    user = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    conn.close()
    return render_template('edit_profile.html', user=user, notif_count=0)

# ─── API ROUTES ───────────────────────────────────────────────────────────────

@app.route('/api/like/<int:project_id>', methods=['POST'])
def toggle_like(project_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    conn = get_db()
    uid = session['user_id']
    existing = conn.execute('SELECT id FROM likes WHERE user_id=? AND project_id=?', (uid, project_id)).fetchone()
    project = conn.execute('SELECT user_id FROM projects WHERE id=?', (project_id,)).fetchone()
    if existing:
        conn.execute('DELETE FROM likes WHERE user_id=? AND project_id=?', (uid, project_id))
        liked = False
    else:
        conn.execute('INSERT INTO likes (user_id, project_id) VALUES (?,?)', (uid, project_id))
        if project and project['user_id'] != uid:
            conn.execute('INSERT INTO notifications (user_id, from_user_id, type, project_id) VALUES (?,?,?,?)',
                         (project['user_id'], uid, 'like', project_id))
        liked = True
    conn.commit()
    count = conn.execute('SELECT COUNT(*) FROM likes WHERE project_id=?', (project_id,)).fetchone()[0]
    conn.close()
    return jsonify({'liked': liked, 'count': count})

@app.route('/api/save/<int:project_id>', methods=['POST'])
def toggle_save(project_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    conn = get_db()
    uid = session['user_id']
    existing = conn.execute('SELECT id FROM saves WHERE user_id=? AND project_id=?', (uid, project_id)).fetchone()
    if existing:
        conn.execute('DELETE FROM saves WHERE user_id=? AND project_id=?', (uid, project_id))
        saved = False
    else:
        conn.execute('INSERT INTO saves (user_id, project_id) VALUES (?,?)', (uid, project_id))
        saved = True
    conn.commit()
    conn.close()
    return jsonify({'saved': saved})

@app.route('/api/comment/<int:project_id>', methods=['POST'])
def add_comment(project_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    data = request.json
    content = data.get('content', '').strip()
    if not content:
        return jsonify({'error': 'Empty comment'}), 400
    conn = get_db()
    uid = session['user_id']
    conn.execute('INSERT INTO comments (user_id, project_id, content) VALUES (?,?,?)', (uid, project_id, content))
    project = conn.execute('SELECT user_id FROM projects WHERE id=?', (project_id,)).fetchone()
    if project and project['user_id'] != uid:
        conn.execute('INSERT INTO notifications (user_id, from_user_id, type, project_id) VALUES (?,?,?,?)',
                     (project['user_id'], uid, 'comment', project_id))
    conn.commit()
    user = conn.execute('SELECT username, avatar FROM users WHERE id=?', (uid,)).fetchone()
    conn.close()
    return jsonify({'username': user['username'], 'avatar': user['avatar'], 'content': content})

@app.route('/api/comments/<int:project_id>')
def get_comments(project_id):
    conn = get_db()
    comments = conn.execute('''
        SELECT c.*, u.username, u.avatar FROM comments c
        JOIN users u ON c.user_id=u.id
        WHERE c.project_id=? ORDER BY c.created_at ASC
    ''', (project_id,)).fetchall()
    conn.close()
    return jsonify([dict(c) for c in comments])

@app.route('/api/bud/<int:user_id>', methods=['POST'])
def toggle_bud(user_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    conn = get_db()
    uid = session['user_id']
    existing = conn.execute('SELECT id FROM tech_buds WHERE follower_id=? AND following_id=?', (uid, user_id)).fetchone()
    if existing:
        conn.execute('DELETE FROM tech_buds WHERE follower_id=? AND following_id=?', (uid, user_id))
        is_bud = False
    else:
        conn.execute('INSERT INTO tech_buds (follower_id, following_id) VALUES (?,?)', (uid, user_id))
        conn.execute('INSERT INTO notifications (user_id, from_user_id, type) VALUES (?,?,?)',
                     (user_id, uid, 'bud'))
        is_bud = True
    conn.commit()
    count = conn.execute('SELECT COUNT(*) FROM tech_buds WHERE following_id=?', (user_id,)).fetchone()[0]
    conn.close()
    return jsonify({'is_bud': is_bud, 'count': count})

@app.route('/project/<int:project_id>')
def project_detail(project_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    uid = session['user_id']
    project = conn.execute('''
        SELECT p.*, u.username, u.avatar, u.full_name,
               (SELECT COUNT(*) FROM likes WHERE project_id=p.id) as like_count,
               (SELECT COUNT(*) FROM comments WHERE project_id=p.id) as comment_count,
               (SELECT id FROM likes WHERE project_id=p.id AND user_id=?) as user_liked,
               (SELECT id FROM saves WHERE project_id=p.id AND user_id=?) as user_saved
        FROM projects p JOIN users u ON p.user_id=u.id WHERE p.id=?
    ''', (uid, uid, project_id)).fetchone()
    comments = conn.execute('''
        SELECT c.*, u.username, u.avatar FROM comments c
        JOIN users u ON c.user_id=u.id WHERE c.project_id=? ORDER BY c.created_at ASC
    ''', (project_id,)).fetchall()
    user = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    notif_count = conn.execute('SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0', (uid,)).fetchone()[0]
    conn.close()
    return render_template('project_detail.html', project=project, comments=comments, user=user, notif_count=notif_count)

if __name__ == '__main__':
    init_db()
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    app.run(debug=True, port=5000)
