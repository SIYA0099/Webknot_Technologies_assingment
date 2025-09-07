# app.py
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint, func
from datetime import datetime

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///events.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)
# -------------------------
# Homepage
# -------------------------
@app.route("/")
def home():
    return "✅ Flask Event Management API is running! Try /events or /reports"

# -------------------------
# Models
# -------------------------
class College(db.Model):
    __tablename__ = "colleges"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False, unique=True)

class Student(db.Model):
    __tablename__ = "students"
    id = db.Column(db.Integer, primary_key=True)
    roll = db.Column(db.String, nullable=False)   # roll number
    name = db.Column(db.String, nullable=False)
    email = db.Column(db.String, nullable=False)
    college_id = db.Column(db.Integer, db.ForeignKey("colleges.id"), nullable=False)
    college = db.relationship("College")

    __table_args__ = (UniqueConstraint('roll', 'college_id', name='u_roll_college'),)

class Event(db.Model):
    __tablename__ = "events"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String, nullable=False)
    type = db.Column(db.String, nullable=False)   # Workshop/Fest/Seminar etc
    date = db.Column(db.Date, nullable=False)
    college_id = db.Column(db.Integer, db.ForeignKey("colleges.id"), nullable=False)
    description = db.Column(db.String)
    college = db.relationship("College")

class Registration(db.Model):
    __tablename__ = "registrations"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    student = db.relationship("Student")
    event = db.relationship("Event")

    __table_args__ = (UniqueConstraint('student_id', 'event_id', name='u_student_event'),)

class Attendance(db.Model):
    __tablename__ = "attendance"
    id = db.Column(db.Integer, primary_key=True)
    registration_id = db.Column(db.Integer, db.ForeignKey("registrations.id"), nullable=False, unique=True)
    status = db.Column(db.String, nullable=False)  # "present" or "absent"
    marked_at = db.Column(db.DateTime, default=datetime.utcnow)
    registration = db.relationship("Registration", backref="attendance")

class Feedback(db.Model):
    __tablename__ = "feedback"
    id = db.Column(db.Integer, primary_key=True)
    registration_id = db.Column(db.Integer, db.ForeignKey("registrations.id"), nullable=False, unique=True)
    rating = db.Column(db.Integer, nullable=False)  # 1-5
    comment = db.Column(db.String)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    registration = db.relationship("Registration", backref="feedback")

# -------------------------
# Admin / College Helpers
# -------------------------
@app.route("/colleges", methods=["POST"])
def create_college():
    data = request.json
    name = data.get("name")
    if not name:
        return jsonify({"error": "name required"}), 400
    c = College(name=name)
    try:
        db.session.add(c)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "college probably exists", "detail": str(e)}), 400
    return jsonify({"id": c.id, "name": c.name}), 201

# -------------------------
# Events
# -------------------------
@app.route("/events", methods=["POST"])
def create_event():
    d = request.json
    try:
        title = d["title"]
        type_ = d["type"]
        date = datetime.strptime(d["date"], "%Y-%m-%d").date()
        college_id = d["college_id"]
    except Exception as e:
        return jsonify({"error": "invalid payload; required fields: title,type,date(YYYY-MM-DD),college_id", "detail": str(e)}), 400

    event = Event(title=title, type=type_, date=date, college_id=college_id, description=d.get("description"))
    db.session.add(event)
    db.session.commit()
    return jsonify({"id": event.id, "title": event.title}), 201

@app.route("/events", methods=["GET"])
def list_events():
    type_filter = request.args.get("type")
    college_id = request.args.get("college_id", type=int)
    q = Event.query
    if type_filter:
        q = q.filter_by(type=type_filter)
    if college_id:
        q = q.filter_by(college_id=college_id)
    events = q.order_by(Event.date.desc()).all()
    out = []
    for e in events:
        out.append({
            "id": e.id, "title": e.title, "type": e.type, "date": e.date.isoformat(),
            "college_id": e.college_id, "description": e.description
        })
    return jsonify(out)

# -------------------------
# Students & Registration
# -------------------------
@app.route("/students", methods=["POST"])
def create_student():
    d = request.json
    try:
        name = d["name"]; roll = d["roll"]; email = d["email"]; college_id = d["college_id"]
    except:
        return jsonify({"error":"name, roll, email, college_id required"}), 400
    s = Student(name=name, roll=roll, email=email, college_id=college_id)
    try:
        db.session.add(s)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "possible duplicate roll for college", "detail": str(e)}), 400
    return jsonify({"id": s.id, "name": s.name}), 201

@app.route("/register", methods=["POST"])
def register_student():
    d = request.json
    try:
        student_id = d["student_id"]; event_id = d["event_id"]
    except:
        return jsonify({"error":"student_id and event_id required"}), 400

    # Ensure event exists
    event = Event.query.get(event_id)
    if not event:
        return jsonify({"error":"event not found"}), 404

    # Ensure student exists
    student = Student.query.get(student_id)
    if not student:
        return jsonify({"error":"student not found"}), 404

    reg = Registration(student_id=student_id, event_id=event_id)
    try:
        db.session.add(reg)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"error":"possibly already registered", "detail": str(e)}), 400
    return jsonify({"registration_id": reg.id, "student_id": student_id, "event_id": event_id}), 201

@app.route("/registrations/<int:event_id>", methods=["GET"])
def registrations_for_event(event_id):
    regs = Registration.query.filter_by(event_id=event_id).all()
    out = []
    for r in regs:
        out.append({
            "registration_id": r.id,
            "student_id": r.student_id,
            "student_name": r.student.name,
            "registered_at": r.registered_at.isoformat()
        })
    return jsonify(out)

# -------------------------
# Attendance
# -------------------------
@app.route("/attendance", methods=["POST"])
def mark_attendance():
    d = request.json
    # Accept either registration_id or (student_id + event_id)
    registration_id = d.get("registration_id")
    if registration_id is None:
        student_id = d.get("student_id")
        event_id = d.get("event_id")
        if student_id is None or event_id is None:
            return jsonify({"error":"Provide registration_id OR student_id + event_id"}), 400
        reg = Registration.query.filter_by(student_id=student_id, event_id=event_id).first()
        if not reg:
            return jsonify({"error":"registration not found"}), 404
        registration_id = reg.id
    else:
        reg = Registration.query.get(registration_id)
        if not reg:
            return jsonify({"error":"registration not found"}), 404

    status = d.get("status", "present").lower()
    if status not in ("present","absent"):
        return jsonify({"error":"status must be 'present' or 'absent'"}), 400

    # Prevent double marking
    existing = Attendance.query.filter_by(registration_id=registration_id).first()
    if existing:
        return jsonify({"error":"attendance already marked for this registration"}), 400

    att = Attendance(registration_id=registration_id, status=status)
    db.session.add(att)
    db.session.commit()
    return jsonify({"attendance_id": att.id, "status": att.status}), 201

@app.route("/attendance/<int:event_id>", methods=["GET"])
def attendance_for_event(event_id):
    regs = Registration.query.filter_by(event_id=event_id).all()
    out = []
    for r in regs:
        att = Attendance.query.filter_by(registration_id=r.id).first()
        out.append({
            "registration_id": r.id,
            "student_id": r.student_id,
            "student_name": r.student.name,
            "attendance": att.status if att else None
        })
    return jsonify(out)

# -------------------------
# Feedback
# -------------------------
@app.route("/feedback", methods=["POST"])
def submit_feedback():
    d = request.json
    registration_id = d.get("registration_id")
    if not registration_id:
        return jsonify({"error":"registration_id required"}), 400
    reg = Registration.query.get(registration_id)
    if not reg:
        return jsonify({"error":"registration not found"}), 404

    # Optionally enforce only attendees can give feedback:
    att = Attendance.query.filter_by(registration_id=registration_id).first()
    if not att or att.status != "present":
        return jsonify({"error":"feedback allowed only for present attendees"}), 400

    rating = d.get("rating")
    if not isinstance(rating, int) or rating < 1 or rating > 5:
        return jsonify({"error":"rating must be integer 1-5"}), 400

    comment = d.get("comment")
    fb = Feedback(registration_id=registration_id, rating=rating, comment=comment)
    try:
        db.session.add(fb)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"error":"feedback already submitted for this registration", "detail": str(e)}), 400
    return jsonify({"feedback_id": fb.id, "rating": fb.rating}), 201

@app.route("/feedback/<int:event_id>", methods=["GET"])
def feedback_for_event(event_id):
    regs = Registration.query.filter_by(event_id=event_id).all()
    out = []
    for r in regs:
        fb = Feedback.query.filter_by(registration_id=r.id).first()
        if fb:
            out.append({
                "registration_id": r.id,
                "student_id": r.student_id,
                "rating": fb.rating,
                "comment": fb.comment
            })
    return jsonify(out)

# -------------------------
# Reports
# -------------------------
@app.route("/reports/events/popularity", methods=["GET"])
def report_event_popularity():
    # Returns events sorted by number of registrations (desc)
    rows = db.session.query(
        Event.id, Event.title, func.count(Registration.id).label("registrations")
    ).outerjoin(Registration, Registration.event_id == Event.id).group_by(Event.id).order_by(func.count(Registration.id).desc()).all()

    out = [{"event_id": r[0], "title": r[1], "registrations": r[2]} for r in rows]
    return jsonify(out)

@app.route("/reports/events/<int:event_id>/attendance_percentage", methods=["GET"])
def report_attendance_percentage(event_id):
    total_regs = db.session.query(Registration).filter_by(event_id=event_id).count()
    present_count = db.session.query(Attendance).join(Registration).filter(Registration.event_id==event_id, Attendance.status=='present').count()
    percent = (present_count / total_regs * 100) if total_regs > 0 else 0.0
    return jsonify({"event_id": event_id, "total_registrations": total_regs, "present": present_count, "attendance_percentage": round(percent,2)})

@app.route("/reports/events/<int:event_id>/average_feedback", methods=["GET"])
def report_avg_feedback(event_id):
    rows = db.session.query(func.avg(Feedback.rating)).join(Registration).filter(Registration.event_id==event_id).scalar()
    avg = float(rows) if rows is not None else None
    return jsonify({"event_id": event_id, "average_feedback": round(avg,2) if avg is not None else None})

@app.route("/reports/students/participation", methods=["GET"])
def report_student_participation():
    # For each student: count attendance where present
    rows = db.session.query(
        Student.id, Student.name, func.count(Attendance.id).label("attended")
    ).join(Registration, Registration.student_id==Student.id).join(Attendance, Attendance.registration_id==Registration.id).filter(Attendance.status=='present').group_by(Student.id).order_by(func.count(Attendance.id).desc()).all()
    out = [{"student_id": r[0], "name": r[1], "events_attended": r[2]} for r in rows]
    return jsonify(out)

@app.route("/reports/students/top3", methods=["GET"])
def report_top3_active_students():
    rows = db.session.query(
        Student.id, Student.name, func.count(Attendance.id).label("attended")
    ).join(Registration, Registration.student_id==Student.id).join(Attendance, Attendance.registration_id==Registration.id).filter(Attendance.status=='present').group_by(Student.id).order_by(func.count(Attendance.id).desc()).limit(3).all()
    out = [{"student_id": r[0], "name": r[1], "events_attended": r[2]} for r in rows]
    return jsonify(out)

# -------------------------
# Simple seed endpoint (helpful for testing)
# -------------------------
@app.route("/seed", methods=["GET","POST"])
def seed():
    # Create sample college, students, event, registrations
    c = College(name="Demo College")
    db.session.add(c)
    db.session.commit()
    s1 = Student(name="Alice", roll="RC101", email="alice@example.com", college_id=c.id)
    s2 = Student(name="Bob", roll="RC102", email="bob@example.com", college_id=c.id)
    db.session.add_all([s1, s2])
    db.session.commit()
    e1 = Event(title="Intro to ML", type="Workshop", date=datetime(2025,9,1).date(), college_id=c.id, description="ML basics")
    e2 = Event(title="College Fest", type="Fest", date=datetime(2025,9,10).date(), college_id=c.id, description="Annual fest")
    db.session.add_all([e1,e2])
    db.session.commit()

    r1 = Registration(student_id=s1.id, event_id=e1.id)
    r2 = Registration(student_id=s2.id, event_id=e1.id)
    r3 = Registration(student_id=s1.id, event_id=e2.id)
    db.session.add_all([r1,r2,r3])
    db.session.commit()

    a1 = Attendance(registration_id=r1.id, status="present")
    a2 = Attendance(registration_id=r2.id, status="absent")
    db.session.add_all([a1,a2])
    db.session.commit()

    return jsonify({"message":"seeded demo data"}), 201
# NEW (works in Flask 3.x)
with app.app_context():
    db.create_all()

# -------------------------
# Run
# -------------------------
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)

