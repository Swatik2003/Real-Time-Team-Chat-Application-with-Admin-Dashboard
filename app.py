from flask import Flask, render_template, request, redirect, session, jsonify
from flask_socketio import SocketIO, emit
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

from extensions import db
from models import User, Team

app = Flask(__name__)
app.secret_key = "secret"

# ---------------- CONFIG ----------------
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///chat.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'

db.init_app(app)
socketio = SocketIO(app, cors_allowed_origins="*")


# ---------------- HELPER FUNCTION ----------------
def assign_team_to_user(user, team_id=None, department=None):
    """
    Auto assign team to user
    Priority:
    1. team_id (manual selection)
    2. department (auto create / match)
    """

    if team_id:
        user.team_id = team_id
        return

    if department:
        team = Team.query.filter_by(name=department).first()

        if not team:
            team = Team(name=department, description="Auto created")
            db.session.add(team)
            db.session.commit()

        user.team_id = team.id


# ---------------- AUTH ----------------
@app.route("/")
def home():
    return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        session.clear()

        if username == "admin" and password == "admin123":
            session["admin"] = True
            session["user"] = "admin"
            return redirect("/admin-dashboard")

        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session["user"] = username
            return redirect("/chat")

        return "Invalid Login"

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = generate_password_hash(request.form.get('password'))

        team_id = request.form.get('team_id')
        department = request.form.get('department')  # optional

        if User.query.filter_by(username=username).first():
            teams = Team.query.all()
            return render_template('register.html', error="User already exists", teams=teams)

        user = User(username=username, password=password)

        # 🔥 AUTO TEAM ASSIGN
        assign_team_to_user(
            user,
            team_id=int(team_id) if team_id else None,
            department=department
        )

        db.session.add(user)
        db.session.commit()

        return redirect('/login')

    teams = Team.query.all()
    return render_template('register.html', teams=teams)


# ---------------- ADMIN ----------------
@app.route('/admin-dashboard')
def admin_dashboard():
    if "admin" not in session:
        return redirect("/login")

    users = User.query.all()
    teams = Team.query.all()
    return render_template('admin_dashboard.html', users=users, teams=teams)


# ---------------- ADD USER ----------------
@app.route('/add-user', methods=['POST'])
def add_user():
    if "admin" not in session:
        return redirect("/login")

    username = request.form['username']
    password = generate_password_hash(request.form['password'])

    team_id = request.form.get('team_id')
    department = request.form.get('department')

    user = User(username=username, password=password)

    assign_team_to_user(
        user,
        team_id=int(team_id) if team_id else None,
        department=department
    )

    db.session.add(user)
    db.session.commit()

    return redirect('/admin-dashboard')


# ---------------- TEAM SYSTEM ----------------
@app.route('/create-team', methods=['POST'])
def create_team():
    if "admin" not in session:
        return redirect("/login")

    name = request.form['team_name']
    description = request.form['description']

    if Team.query.filter_by(name=name).first():
        return redirect('/admin-dashboard')

    team = Team(name=name, description=description)
    db.session.add(team)
    db.session.commit()

    return redirect('/admin-dashboard')


@app.route("/get-teams")
def get_teams():
    teams = Team.query.all()

    data = []
    for t in teams:
        members = [u.username for u in t.users]

        data.append({
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "members": members
        })

    return jsonify(data)


@app.route('/delete-team/<int:id>')
def delete_team(id):
    if "admin" not in session:
        return redirect("/login")

    team = Team.query.get(id)
    if team:
        db.session.delete(team)
        db.session.commit()

    return redirect('/admin-dashboard')


@app.route('/edit-team/<int:id>', methods=['POST'])
def edit_team(id):
    if "admin" not in session:
        return redirect("/login")

    team = Team.query.get(id)
    team.name = request.form['team_name']
    team.description = request.form['description']

    db.session.commit()
    return redirect('/admin-dashboard')


# ---------------- USER MANAGEMENT ----------------
@app.route("/delete-user/<int:id>")
def delete_user(id):
    if "admin" not in session:
        return redirect("/login")

    user = User.query.get(id)
    if user:
        db.session.delete(user)
        db.session.commit()

    return redirect("/admin-dashboard")


@app.route("/delete-user-by-name/<username>")
def delete_user_by_name(username):
    user = User.query.filter_by(username=username).first()
    if user:
        db.session.delete(user)
        db.session.commit()
    return "OK"


@app.route("/edit-user-name", methods=["POST"])
def edit_user_name():
    data = request.get_json()

    user = User.query.filter_by(username=data["old_username"]).first()
    if user:
        user.username = data["new_username"]
        db.session.commit()

    return "OK"


# ---------------- CHAT ----------------
@app.route("/chat")
def chat():
    if "user" not in session:
        return redirect("/login")

    users = User.query.all()
    return render_template("chat.html", users=users, current_user=session["user"])


# ---------------- MESSAGE MODEL ----------------
class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender = db.Column(db.String(100))
    receiver = db.Column(db.String(100))
    text = db.Column(db.String(500))
    file = db.Column(db.String(200))
    status = db.Column(db.String(50), default="sent")
    time = db.Column(db.DateTime, default=datetime.utcnow)

# ---------------- GET MESSAGES ----------------
@app.route("/get_messages/<username>")
def get_messages(username):
    if "user" not in session:
        return jsonify([])

    current_user = session["user"]

    messages = Message.query.filter(
        ((Message.sender == current_user) & (Message.receiver == username)) |
        ((Message.sender == username) & (Message.receiver == current_user))
    ).order_by(Message.time.asc()).all()

    data = []
    for m in messages:
        data.append({
            "sender": m.sender,
            "receiver": m.receiver,
            "text": m.text,
            "file": m.file
        })

    return jsonify(data)

# ---------------- SOCKET ----------------
users_online = {}

@socketio.on("join")
def join(data):
    users_online[data["username"]] = request.sid
    emit("online_users", list(users_online.keys()), broadcast=True)


@socketio.on("send_message")
def send_message(data):
    msg = Message(
        sender=data["sender"],
        receiver=data["receiver"],
        text=data.get("text"),
        file=data.get("file")
    )
    db.session.add(msg)
    db.session.commit()

    if data["receiver"] in users_online:
        emit("receive_message", data, room=users_online[data["receiver"]])

    emit("receive_message", data, room=request.sid)


@socketio.on("disconnect")
def disconnect():
    for user, sid in list(users_online.items()):
        if sid == request.sid:
            users_online.pop(user)
            break

    emit("online_users", list(users_online.keys()), broadcast=True)

# ---------------- FILE UPLOAD ----------------
@app.route('/upload', methods=['POST'])
def upload():
    if "user" not in session:
        return jsonify({"error": "Not logged in"})

    file = request.files.get('file')

    if not file:
        return jsonify({"error": "No file"})

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
    file.save(filepath)

    return jsonify({
        "status": "ok",
        "filename": file.filename
    })


# ---------------- AUDIO UPLOAD ----------------
@app.route('/upload-audio', methods=['POST'])
def upload_audio():
    if "user" not in session:
        return jsonify({"error": "Not logged in"})

    audio = request.files.get('audio')

    if not audio:
        return jsonify({"error": "No audio"})

    filename = f"audio_{datetime.utcnow().timestamp()}.wav"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    audio.save(filepath)

    return jsonify({
        "status": "ok",
        "filename": filename
    })
# ---------------- RUN ----------------
""" if __name__ == "__main__":
    if not os.path.exists("static/uploads"):
        os.makedirs("static/uploads")

    with app.app_context():
        db.create_all()

    socketio.run(app, debug=True, port=5006, use_reloader=False) """

import webbrowser

if __name__ == "__main__":
    if not os.path.exists("static/uploads"):
        os.makedirs("static/uploads")

    with app.app_context():
        db.create_all()

    webbrowser.open("http://127.0.0.1:5006")

    socketio.run(app, debug=True, port=5006, use_reloader=False)