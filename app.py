import os
import re
import smtplib
from datetime import datetime, timedelta
from collections import Counter
from functools import wraps
from email.mime.text import MIMEText
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from fpdf import FPDF

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'aurora_super_secret_key_2026')

# Database Configuration
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'aurora_meetings_db'
}

def get_db():
    return mysql.connector.connect(**db_config)

# --- Decorators ---
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_id' not in session:
            flash('Admin access required.', 'danger')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def log_activity(user_id, action, details=""):
    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute("INSERT INTO activity_logs (user_id, action, details) VALUES (%s, %s, %s)",
                       (user_id, action, details))
        db.commit()
        cursor.close()
        db.close()
    except Exception as e:
        print(f"Logging error: {e}")

# --- Custom AI Summary Engine ---
def custom_ai_summarize(text):
    if not text or len(text.strip()) < 20:
        return "Not enough text to generate insights.", "", "", "Neutral", ""

    # 1. Extract Sentences
    sentences = re.split(r'(?<=[.!?]) +', text.replace('\n', ' '))
    sentences = [s.strip() for s in sentences if len(s) > 10]
    
    # 2. Word Frequency for Extractive Summarization
    words = re.findall(r'\b\w+\b', text.lower())
    stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'can', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from', 'as', 'into', 'through', 'during', 'before', 'after', 'and', 'but', 'or', 'nor', 'not', 'so', 'yet', 'both', 'either', 'neither', 'each', 'every', 'all', 'any', 'few', 'more', 'most', 'other', 'some', 'such', 'no', 'only', 'own', 'same', 'than', 'too', 'very', 'just', 'because', 'it', 'its', 'this', 'that', 'these', 'those', 'i', 'me', 'my', 'we', 'our', 'you', 'your', 'he', 'him', 'his', 'she', 'her', 'they', 'them', 'their'}
    filtered_words = [w for w in words if w not in stop_words and len(w) > 2]
    word_freq = Counter(filtered_words)
    
    # Score sentences
    sentence_scores = {}
    for i, sentence in enumerate(sentences):
        score = 0
        for word in re.findall(r'\b\w+\b', sentence.lower()):
            if word in word_freq:
                score += word_freq[word]
        sentence_scores[i] = score / (len(sentence.split()) + 1) # Normalize by length

    # Top 30% sentences for summary
    top_n = max(1, int(len(sentences) * 0.3))
    top_sentences_idx = sorted(sentence_scores, key=sentence_scores.get, reverse=True)[:top_n]
    summary_text = ' '.join([sentences[i] for i in sorted(top_sentences_idx)])

    # 3. Detect Decisions and Discussions
    decisions = [s for s in sentences if re.search(r'\b(decided|agreed|approved|resolved|finalized)\b', s, re.I)]
    discussions = [s for s in sentences if re.search(r'\b(discussed|debated|reviewed|explored|considered)\b', s, re.I)]

    # 4. Basic Sentiment Analysis
    positive_words = {'good', 'great', 'excellent', 'success', 'positive', 'happy', 'approved', 'resolved', 'efficient'}
    negative_words = {'bad', 'poor', 'fail', 'issue', 'problem', 'delay', 'rejected', 'concern', 'negative'}
    
    pos_count = sum(1 for w in filtered_words if w in positive_words)
    neg_count = sum(1 for w in filtered_words if w in negative_words)
    
    if pos_count > neg_count + 1: sentiment = "Positive"
    elif neg_count > pos_count + 1: sentiment = "Negative"
    else: sentiment = "Neutral"

    # 5. Generate Insights
    insights = f"Meeting covered {len(sentences)} key points. "
    if decisions: insights += f"{len(decisions)} major decisions were finalized. "
    if neg_count > pos_count: insights += "Several concerns were raised requiring follow-up."

    return summary_text, ' | '.join(decisions[:3]), ' | '.join(discussions[:3]), sentiment, insights

def extract_action_items(text):
    items = []
    # Look for patterns like "Action: ...", "TODO: ...", or sentences with "needs to", "will", "must"
    patterns = [
        r'(?:action|todo|task)[:\s]+([^.!?]+)',
        r'([^.!?]*(?:needs to|must|will|should|has to)\s+[^.!?]+[.!?])'
    ]
    for pattern in patterns:
        matches = re.findall(pattern, text, re.I)
        for match in matches:
            clean_match = match.strip().capitalize()
            if len(clean_match) > 10 and clean_match not in items:
                items.append(clean_match)
    return list(set(items))[:5] # Limit to 5 items

# --- Authentication Routes ---
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        
        if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
            flash('Invalid email format.', 'danger')
            return redirect(url_for('signup'))

        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            flash('Email already registered.', 'warning')
        else:
            hashed_pw = generate_password_hash(password)
            cursor.execute("INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
                           (name, email, hashed_pw))
            db.commit()
            log_activity(cursor.lastrowid, 'User Registration', f'New user {email} registered')
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        cursor.close()
        db.close()
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            log_activity(user['id'], 'User Login', f'User {email} logged in')
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    if 'user_id' in session:
        log_activity(session['user_id'], 'User Logout', f'User {session.get("user_name")} logged out')
    session.clear()
    return redirect(url_for('index'))

@app.route('/forgot-password')
def forgot_password():
    flash('Password reset link sent to your email (Demo).', 'info')
    return redirect(url_for('login'))

# --- Dashboard & Meetings ---
@app.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    uid = session['user_id']
    
    cursor.execute("SELECT COUNT(*) as total FROM meetings WHERE user_id = %s", (uid,))
    total = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as upcoming FROM meetings WHERE user_id = %s AND status = 'upcoming'", (uid,))
    upcoming = cursor.fetchone()['upcoming']
    
    cursor.execute("SELECT COUNT(*) as completed FROM meetings WHERE user_id = %s AND status = 'completed'", (uid,))
    completed = cursor.fetchone()['completed']
    
    cursor.execute("SELECT COUNT(*) as actions FROM action_items ai JOIN meetings m ON ai.meeting_id = m.id WHERE m.user_id = %s AND ai.status != 'completed'", (uid,))
    actions = cursor.fetchone()['actions']

    # Chart Data
    cursor.execute("SELECT status, COUNT(*) as count FROM meetings WHERE user_id = %s GROUP BY status", (uid,))
    chart_data = cursor.fetchall()
    
    cursor.close()
    db.close()
    
    return render_template('dashboard.html', total=total, upcoming=upcoming, completed=completed, actions=actions, chart_data=chart_data)

@app.route('/meetings')
@login_required
def meetings():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    search = request.args.get('search', '')
    status_filter = request.args.get('status', '')
    
    query = "SELECT * FROM meetings WHERE user_id = %s"
    params = [session['user_id']]
    
    if search:
        query += " AND (title LIKE %s OR description LIKE %s)"
        params.extend([f'%{search}%', f'%{search}%'])
    if status_filter:
        query += " AND status = %s"
        params.append(status_filter)
        
    query += " ORDER BY date DESC, time DESC"
    
    cursor.execute(query, tuple(params))
    meeting_list = cursor.fetchall()
    cursor.close()
    db.close()
    return render_template('create_meeting.html', meetings=meeting_list, search=search, status_filter=status_filter)

@app.route('/meeting/create', methods=['GET', 'POST'])
@login_required
def create_meeting():
    if request.method == 'POST':
        db = get_db()
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO meetings (user_id, title, date, time, participants, description, status) 
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            session['user_id'], request.form['title'], request.form['date'], 
            request.form['time'], request.form['participants'], request.form['description'], 'upcoming'
        ))
        meeting_id = cursor.lastrowid
        db.commit()
        
        # Handle Agendas
        agenda_titles = request.form.getlist('agenda_title[]')
        for i, title in enumerate(agenda_titles):
            if title.strip():
                cursor.execute("INSERT INTO agendas (meeting_id, title, order_index) VALUES (%s, %s, %s)",
                               (meeting_id, title, i))
        
        log_activity(session['user_id'], 'Meeting Created', f'Meeting: {request.form["title"]}')
        db.commit()
        cursor.close()
        db.close()
        flash('Meeting created successfully!', 'success')
        return redirect(url_for('meetings'))
    return render_template('create_meeting.html', meetings=[])

@app.route('/meeting/<int:meeting_id>')
@login_required
def meeting_details(meeting_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM meetings WHERE id = %s AND user_id = %s", (meeting_id, session['user_id']))
    meeting = cursor.fetchone()
    if not meeting:
        flash('Meeting not found.', 'danger')
        return redirect(url_for('meetings'))
        
    cursor.execute("SELECT * FROM agendas WHERE meeting_id = %s ORDER BY order_index", (meeting_id,))
    agendas = cursor.fetchall()
    
    cursor.execute("SELECT * FROM meeting_notes WHERE meeting_id = %s", (meeting_id,))
    notes = cursor.fetchone()
    
    cursor.execute("SELECT * FROM summaries WHERE meeting_id = %s", (meeting_id,))
    summary = cursor.fetchone()
    
    cursor.execute("SELECT * FROM action_items WHERE meeting_id = %s", (meeting_id,))
    action_items = cursor.fetchall()
    
    cursor.close()
    db.close()
    return render_template('meeting_details.html', meeting=meeting, agendas=agendas, notes=notes, summary=summary, action_items=action_items)

@app.route('/meeting/<int:meeting_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_meeting(meeting_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM meetings WHERE id = %s AND user_id = %s", (meeting_id, session['user_id']))
    meeting = cursor.fetchone()
    
    if request.method == 'POST':
        cursor.execute("""
            UPDATE meetings SET title=%s, date=%s, time=%s, participants=%s, description=%s, status=%s 
            WHERE id=%s AND user_id=%s
        """, (request.form['title'], request.form['date'], request.form['time'], 
              request.form['participants'], request.form['description'], request.form['status'], 
              meeting_id, session['user_id']))
        log_activity(session['user_id'], 'Meeting Updated', f'Meeting ID: {meeting_id}')
        db.commit()
        flash('Meeting updated successfully!', 'success')
        return redirect(url_for('meeting_details', meeting_id=meeting_id))
        
    cursor.close()
    db.close()
    return render_template('edit_meeting.html', meeting=meeting)

@app.route('/meeting/<int:meeting_id>/delete')
@login_required
def delete_meeting(meeting_id):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("DELETE FROM meetings WHERE id = %s AND user_id = %s", (meeting_id, session['user_id']))
    log_activity(session['user_id'], 'Meeting Deleted', f'Meeting ID: {meeting_id}')
    db.commit()
    cursor.close()
    db.close()
    flash('Meeting deleted.', 'info')
    return redirect(url_for('meetings'))

# --- Notes, AI, Action Items ---
@app.route('/meeting/<int:meeting_id>/notes', methods=['POST'])
@login_required
def save_notes(meeting_id):
    content = request.form['content']
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        INSERT INTO meeting_notes (meeting_id, content) VALUES (%s, %s)
        ON DUPLICATE KEY UPDATE content = VALUES(content)
    """, (meeting_id, content))
    db.commit()
    cursor.close()
    db.close()
    flash('Notes saved!', 'success')
    return redirect(url_for('meeting_details', meeting_id=meeting_id))

@app.route('/meeting/<int:meeting_id>/generate-ai')
@login_required
def generate_ai(meeting_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT content FROM meeting_notes WHERE meeting_id = %s", (meeting_id,))
    note = cursor.fetchone()
    
    if not note or not note['content']:
        flash('Please add meeting notes first.', 'warning')
        return redirect(url_for('meeting_details', meeting_id=meeting_id))
        
    summary, decisions, discussions, sentiment, insights = custom_ai_summarize(note['content'])
    
    cursor.execute("""
        INSERT INTO summaries (meeting_id, summary_text, decisions, discussions, sentiment, insights) 
        VALUES (%s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE summary_text=VALUES(summary_text), decisions=VALUES(decisions), 
        discussions=VALUES(discussions), sentiment=VALUES(sentiment), insights=VALUES(insights)
    """, (meeting_id, summary, decisions, discussions, sentiment, insights))
    
    # Auto-generate action items
    items = extract_action_items(note['content'])
    for item in items:
        cursor.execute("INSERT INTO action_items (meeting_id, task) VALUES (%s, %s)", (meeting_id, item))
        
    log_activity(session['user_id'], 'AI Summary Generated', f'Meeting ID: {meeting_id}')
    db.commit()
    cursor.close()
    db.close()
    flash('AI Insights generated!', 'success')
    return redirect(url_for('meeting_details', meeting_id=meeting_id))

@app.route('/action-item/<int:item_id>/update', methods=['POST'])
@login_required
def update_action_item(item_id):
    status = request.form['status']
    db = get_db()
    cursor = db.cursor()
    cursor.execute("UPDATE action_items SET status = %s WHERE id = %s", (status, item_id))
    db.commit()
    cursor.close()
    db.close()
    return jsonify({'success': True})

# --- PDF & Email ---
@app.route('/meeting/<int:meeting_id>/export-pdf')
@login_required
def export_pdf(meeting_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM meetings WHERE id = %s", (meeting_id,))
    meeting = cursor.fetchone()
    cursor.execute("SELECT * FROM summaries WHERE meeting_id = %s", (meeting_id,))
    summary = cursor.fetchone()
    cursor.execute("SELECT * FROM action_items WHERE meeting_id = %s", (meeting_id,))
    actions = cursor.fetchall()
    cursor.close()
    db.close()

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 10, f"Aurora Meetings AI: {meeting['title']}", 0, 1, 'C')
    pdf.ln(10)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 10, "Meeting Details", 0, 1)
    pdf.set_font("Arial", '', 10)
    pdf.cell(0, 8, f"Date: {meeting['date']} | Time: {meeting['time']} | Status: {meeting['status']}", 0, 1)
    pdf.multi_cell(0, 6, f"Description: {meeting['description'] or 'N/A'}")
    pdf.ln(5)

    if summary:
        pdf.set_font("Arial", 'B', 12)
        pdf.cell(0, 10, "AI Summary & Insights", 0, 1)
        pdf.set_font("Arial", '', 10)
        pdf.multi_cell(0, 6, summary['summary_text'])
        pdf.cell(0, 8, f"Sentiment: {summary['sentiment']}", 0, 1)
        pdf.ln(5)

    if actions:
        pdf.set_font("Arial", 'B', 12)
        pdf.cell(0, 10, "Action Items", 0, 1)
        pdf.set_font("Arial", '', 10)
        for action in actions:
            pdf.cell(0, 8, f"- [{action['priority'].upper()}] {action['task']} (Status: {action['status']})", 0, 1)

    pdf_path = f"meeting_{meeting_id}_report.pdf"
    pdf.output(pdf_path)
    return send_file(pdf_path, as_attachment=True)

@app.route('/meeting/<int:meeting_id>/send-reminder', methods=['POST'])
@login_required
def send_reminder(meeting_id):
    # In production, this would be handled by a Celery/Cron job. Here we simulate immediate sending.
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM meetings WHERE id = %s", (meeting_id,))
        meeting = cursor.fetchone()
        
        # SMTP Setup (Replace with real credentials)
        msg = MIMEText(f"Reminder: Meeting '{meeting['title']}' is scheduled for {meeting['date']} at {meeting['time']}.")
        msg['Subject'] = f"Aurora AI Reminder: {meeting['title']}"
        msg['From'] = 'noreply@aurora.ai'
        msg['To'] = 'user@example.com' # Replace with actual user email

        # server = smtplib.SMTP('smtp.gmail.com', 587)
        # server.starttls()
        # server.login('your_email@gmail.com', 'your_password')
        # server.send_message(msg)
        # server.quit()
        
        cursor.execute("INSERT INTO email_reminders (meeting_id, user_id, scheduled_at, sent_at, status) VALUES (%s, %s, NOW(), NOW(), 'sent')",
                       (meeting_id, session['user_id']))
        db.commit()
        cursor.close()
        db.close()
        flash('Reminder sent successfully!', 'success')
    except Exception as e:
        flash(f'Failed to send reminder: {str(e)}', 'danger')
    return redirect(url_for('meeting_details', meeting_id=meeting_id))

# --- Profile ---
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (session['user_id'],))
    user = cursor.fetchone()
    
    if request.method == 'POST':
        cursor.execute("""
            UPDATE users SET name=%s, phone=%s, bio=%s WHERE id=%s
        """, (request.form['name'], request.form['phone'], request.form['bio'], session['user_id']))
        session['user_name'] = request.form['name']
        db.commit()
        flash('Profile updated!', 'success')
        return redirect(url_for('profile'))
        
    cursor.close()
    db.close()
    return render_template('profile.html', user=user)

# --- Admin Panel ---
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admin WHERE email = %s", (request.form['email'],))
        admin = cursor.fetchone()
        if admin and request.form['password'] == 'admin123':
            session['admin_id'] = admin['id']
            session['admin_name'] = admin['name']
            return redirect(url_for('admin_dashboard'))
        flash('Invalid admin credentials.', 'danger')
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT COUNT(*) as total FROM users")
    total_users = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as total FROM meetings")
    total_meetings = cursor.fetchone()['total']
    cursor.execute("SELECT * FROM activity_logs ORDER BY created_at DESC LIMIT 10")
    recent_logs = cursor.fetchall()
    cursor.close()
    db.close()
    return render_template('admin_dashboard.html', total_users=total_users, total_meetings=total_meetings, recent_logs=recent_logs)

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    return redirect(url_for('admin_login'))

if __name__ == '__main__':
    app.run(debug=True)