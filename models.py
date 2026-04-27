from extensions import db

# =========================
# TEAM MODEL
# =========================
class Team(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)

    # ✅ CORRECT RELATIONSHIP NAME
    users = db.relationship('User', backref='team', cascade="all, delete", lazy=True)

    def __repr__(self):
        return f"<Team {self.name}>"


# =========================
# USER MODEL
# =========================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)

    password = db.Column(db.String(200), nullable=False)

    # TEAM LINK
    team_id = db.Column(db.Integer, db.ForeignKey('team.id'), nullable=True)

    def __repr__(self):
        return f"<User {self.username}>"