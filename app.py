from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_socketio import SocketIO, emit, join_room, leave_room
from werkzeug.utils import secure_filename
import os
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'  # Ganti dengan key rahasia
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024  # 2MB max

# Buat folder uploads jika belum ada
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
socketio = SocketIO(app, cors_allowed_origins="*")

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Model Database - Tetap sama
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    bio = db.Column(db.Text)
    interests = db.Column(db.String(200))  # e.g., "music, travel"
    location = db.Column(db.String(100))
    photo_path = db.Column(db.String(200))  # Path foto, e.g., "uploads/user1.jpg"
    matches = db.relationship('Match', backref='user1', foreign_keys='Match.user1_id')
    messages = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender')

class Match(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user1_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    user2_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    room = db.Column(db.String(50))  # e.g., "user1_user2"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('swipe'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'], method='pbkdf2:sha256')
        bio = request.form.get('bio', '')
        interests = request.form.get('interests', '')
        location = request.form.get('location', '')

        if User.query.filter_by(username=username).first():
            flash('Username sudah ada!')
            return redirect(url_for('register'))

        new_user = User(username=username, email=email, password=password, bio=bio, interests=interests, location=location)
        db.session.add(new_user)
        db.session.commit()
        flash('Registrasi berhasil! Silakan login.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password, request.form['password']):
            login_user(user)
            return redirect(url_for('swipe'))
        flash('Username atau password salah!')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        current_user.bio = request.form.get('bio', current_user.bio)
        current_user.interests = request.form.get('interests', current_user.interests)
        current_user.location = request.form.get('location', current_user.location)
        
        # Handle upload foto
        if 'photo' in request.files:
            file = request.files['photo']
            if file.filename != '' and allowed_file(file.filename):
                filename = secure_filename(f"{current_user.id}_{file.filename}")
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                current_user.photo_path = f"uploads/{filename}"
                db.session.commit()
                flash('Foto berhasil diupload!')
            else:
                flash('File tidak valid! Gunakan JPG/PNG.')
        
        db.session.commit()
        flash('Profil diperbarui!')
    return render_template('profile.html', user=current_user)

@app.route('/swipe')
@login_required
def swipe():
    # Ambil user lain yang belum match (sederhana, random 5 user)
    other_users = User.query.filter(User.id != current_user.id).limit(5).all()
    return render_template('swipe.html', users=other_users)

@app.route('/like/<int:user_id>', methods=['POST'])
@login_required
def like(user_id):
    other_user = User.query.get(user_id)
    if other_user:
        # Cek mutual like (sederhana, asumsikan like disimpan di match)
        existing_match = Match.query.filter(
            ((Match.user1_id == current_user.id) & (Match.user2_id == user_id)) |
            ((Match.user1_id == user_id) & (Match.user2_id == current_user.id))
        ).first()
        if not existing_match:
            match = Match(user1_id=current_user.id, user2_id=user_id)
            db.session.add(match)
            db.session.commit()
            # Return match_id untuk redirect ke chat
            return jsonify({'status': 'match', 'match_id': match.id})
        else:
            return jsonify({'status': 'already_matched'})
    return jsonify({'status': 'error'})

@app.route('/matches')
@login_required
def matches():
    # Ambil semua matches user
    user_matches = Match.query.filter(
        ((Match.user1_id == current_user.id) | (Match.user2_id == current_user.id))
    ).all()
    matches_list = []
    for m in user_matches:
        other_id = m.user2_id if m.user1_id == current_user.id else m.user1_id
        other_user = User.query.get(other_id)
        if other_user:
            # Ambil pesan terakhir untuk preview
            last_message = Message.query.filter(
                ((Message.sender_id == current_user.id) & (Message.receiver_id == other_id)) |
                ((Message.sender_id == other_id) & (Message.receiver_id == current_user.id))
            ).order_by(Message.timestamp.desc()).first()
            matches_list.append({
                'match': m,
                'user': other_user,
                'last_message': last_message.content if last_message else 'Mulai chat!'
            })
    return render_template('matches.html', matches=matches_list)

@app.route('/chat/<int:match_id>')
@login_required
def chat(match_id):
    match = Match.query.get(match_id)
    if match and (match.user1_id == current_user.id or match.user2_id == current_user.id):
        other_user_id = match.user2_id if match.user1_id == current_user.id else match.user1_id
        other_user = User.query.get(other_user_id)
        messages = Message.query.filter(
            ((Message.sender_id == current_user.id) & (Message.receiver_id == other_user_id)) |
            ((Message.sender_id == other_user_id) & (Message.receiver_id == current_user.id))
        ).order_by(Message.timestamp).all()
        room = f"{min(current_user.id, other_user_id)}_{max(current_user.id, other_user_id)}"
        return render_template('chat.html', other_user=other_user, messages=messages, room=room, current_user=current_user)
    return redirect(url_for('swipe'))

@app.route('/send_message', methods=['POST'])
@login_required
def send_message():
    data = request.json
    receiver_id = data['receiver_id']
    content = data['content']
    room = data['room']
    message = Message(sender_id=current_user.id, receiver_id=receiver_id, content=content, room=room)
    db.session.add(message)
    db.session.commit()
    socketio.emit('new_message', {'sender': current_user.username, 'content': content, 'timestamp': message.timestamp.isoformat()}, room=room)
    return jsonify({'status': 'sent'})

# SocketIO Events - Tetap sama
@socketio.on('join')
def on_join(data):
    room = data['room']
    join_room(room)
    emit('status', {'msg': f'{request.sid} has joined the room.'}, room=room)

@socketio.on('leave')
def on_leave(data):
    room = data['room']
    leave_room(room)
    emit('status', {'msg': f'{request.sid} has left the room.'}, room=room)

@socketio.on('typing')
def on_typing(data):
    room = data['room']
    username = data['username']
    emit('typing', {'username': username}, room=room)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    port = int(os.environ.get("PORT", 5000))
    socketio.run(app, host='0.0.0.0', port=port)