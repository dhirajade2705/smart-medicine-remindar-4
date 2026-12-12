from datetime import datetime, timezone
from . import db

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    medicines = db.relationship("Medicine", backref="owner", cascade="all, delete-orphan")

class Medicine(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    medicine_name = db.Column(db.String(120), nullable=False)
    dosage = db.Column(db.String(80), nullable=False)
    medicine_type = db.Column(db.String(40), default="Tablet")
    quantity = db.Column(db.Integer, default=0)
    low_stock_threshold = db.Column(db.Integer, default=5)
    start_date = db.Column(db.String(10))
    end_date = db.Column(db.String(10))
    expiry_date = db.Column(db.String(10))
    instructions = db.Column(db.String(300), default="")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicine.id"), nullable=False)
    scheduled_time = db.Column(db.String(5), nullable=False) # local HH:MM
    frequency = db.Column(db.String(20), default="Daily")
    schedule_days = db.Column(db.String(30), default="0,1,2,3,4,5,6")
    is_active = db.Column(db.Boolean, default=True)

class Reminder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicine.id"), nullable=False)
    scheduled_datetime = db.Column(db.String(25), nullable=False)
    status = db.Column(db.String(20), default="Upcoming")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
