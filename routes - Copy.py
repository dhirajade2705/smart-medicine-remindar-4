import os
from datetime import datetime, date, timedelta
import requests
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from . import db
from .models import User, Medicine, Schedule, Reminder

api = Blueprint("api", __name__)

def uid(): return int(get_jwt_identity())
def medicine_json(m):
    return {"id":m.id,"medicine_name":m.medicine_name,"dosage":m.dosage,"medicine_type":m.medicine_type,
            "quantity":m.quantity,"low_stock_threshold":m.low_stock_threshold,"start_date":m.start_date,
            "end_date":m.end_date,"expiry_date":m.expiry_date,"instructions":m.instructions}

@api.post("/register")
def register():
    d=request.get_json() or {}
    email=(d.get("email") or "").strip().lower()
    password=d.get("password") or ""
    username=(d.get("username") or "").strip()
    if not email or not password or not username: return jsonify(error="Username, email and password are required"),400
    if len(password)<8: return jsonify(error="Password must be at least 8 characters"),400
    if User.query.filter_by(email=email).first(): return jsonify(error="Account already exists"),409
    u=User(username=username,email=email,password_hash=generate_password_hash(password))
    db.session.add(u); db.session.commit()
    return jsonify(message="Registered successfully"),201

@api.post("/login")
def login():
    d=request.get_json() or {}; email=(d.get("email") or "").strip().lower()
    u=User.query.filter_by(email=email).first()
    if not u or not check_password_hash(u.password_hash,d.get("password") or ""):
        return jsonify(error="Invalid email or password"),401
    return jsonify(access_token=create_access_token(identity=str(u.id)), user={"username":u.username,"email":u.email})

@api.get("/profile")
@jwt_required()
def profile():
    u=db.session.get(User,uid())
    return jsonify(username=u.username,email=u.email)

@api.get("/medicines")
@jwt_required()
def medicines():
    return jsonify([medicine_json(m) for m in Medicine.query.filter_by(user_id=uid()).order_by(Medicine.id.desc()).all()])

@api.post("/medicines")
@jwt_required()
def add_medicine():
    d=request.get_json() or {}
    name=(d.get("medicine_name") or "").strip(); dosage=(d.get("dosage") or "").strip()
    if not name or not dosage: return jsonify(error="Medicine name and dosage are required"),400
    try: qty=max(0,int(d.get("quantity",0)))
    except (ValueError,TypeError): return jsonify(error="Quantity must be a whole number"),400
    m=Medicine(user_id=uid(),medicine_name=name,dosage=dosage,medicine_type=d.get("medicine_type","Tablet"),
       quantity=qty,low_stock_threshold=int(d.get("low_stock_threshold",5)),start_date=d.get("start_date"),
       end_date=d.get("end_date"),expiry_date=d.get("expiry_date"),instructions=d.get("instructions",""))
    db.session.add(m); db.session.commit()
    return jsonify(medicine_json(m)),201

@api.route("/medicines/<int:mid>",methods=["PUT","DELETE"])
@jwt_required()
def medicine_detail(mid):
    m=Medicine.query.filter_by(id=mid,user_id=uid()).first_or_404()
    if request.method=="DELETE":
        Schedule.query.filter_by(medicine_id=m.id,user_id=uid()).delete()
        Reminder.query.filter_by(medicine_id=m.id,user_id=uid()).delete()
        db.session.delete(m); db.session.commit(); return jsonify(message="Deleted")
    d=request.get_json() or {}
    for key in ["medicine_name","dosage","medicine_type","start_date","end_date","expiry_date","instructions"]:
        if key in d: setattr(m,key,d[key])
    if "quantity" in d: m.quantity=max(0,int(d["quantity"]))
    db.session.commit(); return jsonify(medicine_json(m))

@api.get("/schedules")
@jwt_required()
def get_schedules():
    rows=Schedule.query.filter_by(user_id=uid()).all()
    return jsonify([{"id":s.id,"medicine_id":s.medicine_id,"scheduled_time":s.scheduled_time,
      "frequency":s.frequency,"schedule_days":s.schedule_days} for s in rows])

@api.post("/schedules")
@jwt_required()
def add_schedule():
    d=request.get_json() or {}
    m=Medicine.query.filter_by(id=d.get("medicine_id"),user_id=uid()).first()
    t=d.get("scheduled_time","")
    if not m or len(t)!=5 or t[2]!=":": return jsonify(error="Choose a valid medicine and time (HH:MM)"),400
    s=Schedule(user_id=uid(),medicine_id=m.id,scheduled_time=t,frequency=d.get("frequency","Daily"),
      schedule_days=d.get("schedule_days","0,1,2,3,4,5,6"))
    db.session.add(s); db.session.commit()
    return jsonify(id=s.id,message="Schedule saved"),201

@api.get("/reminders")
@jwt_required()
def reminders():
    rows=Reminder.query.filter_by(user_id=uid()).order_by(Reminder.scheduled_datetime.desc()).limit(100).all()
    return jsonify([{"id":r.id,"medicine_id":r.medicine_id,"medicine_name":db.session.get(Medicine,r.medicine_id).medicine_name,
      "scheduled_datetime":r.scheduled_datetime,"status":r.status} for r in rows])

@api.post("/reminders/<int:rid>/<action>")
@jwt_required()
def reminder_action(rid,action):
    r=Reminder.query.filter_by(id=rid,user_id=uid()).first_or_404()
    if action not in ("taken","skipped"): return jsonify(error="Invalid action"),400
    r.status=action.title()
    if action=="taken":
        m=Medicine.query.filter_by(id=r.medicine_id,user_id=uid()).first()
        if m and m.quantity>0: m.quantity-=1
    db.session.commit()
    return jsonify(message=f"Marked {r.status.lower()}")

@api.get("/history")
@jwt_required()
def history():
    return reminders()

@api.get("/adherence")
@jwt_required()
def adherence():
    rows=Reminder.query.filter_by(user_id=uid()).all()
    total=len(rows); taken=sum(r.status=="Taken" for r in rows)
    return jsonify(total_scheduled=total,total_taken=taken,total_missed=sum(r.status=="Missed" for r in rows),
                   adherence_percentage=round(taken/total*100,1) if total else 0)

@api.get("/stock/low")
@jwt_required()
def low_stock():
    rows=Medicine.query.filter_by(user_id=uid()).all()
    return jsonify([medicine_json(m) for m in rows if m.quantity<=m.low_stock_threshold])

@api.get("/external/medicine-search")
def medicine_search():
    q=request.args.get("q","").strip()
    if not q: return jsonify(error="Pass ?q=medicine-name"),400
    try:
        res=requests.get("https://rxnav.nlm.nih.gov/REST/drugs.json",params={"name":q},timeout=8)
        res.raise_for_status(); return jsonify(res.json())
    except requests.RequestException:
        return jsonify(error="Medicine information service is temporarily unavailable"),502

@api.get("/external/fda")
def fda_search():
    q=request.args.get("q","").strip()
    if not q: return jsonify(error="Pass ?q=medicine-name"),400
    try:
        res=requests.get("https://api.fda.gov/drug/label.json",params={"search":f'openfda.generic_name:"{q}"',"limit":5},timeout=8)
        res.raise_for_status(); return jsonify(res.json())
    except requests.RequestException:
        return jsonify(error="OpenFDA service is temporarily unavailable"),502

@api.post("/chatbot")
@jwt_required()
def chatbot():
    d=request.get_json() or {}; message=(d.get("message") or "").strip()
    if not message: return jsonify(error="Message is required"),400
    key=os.getenv("GROQ_API_KEY")
    if key:
        try:
            from groq import Groq
            client=Groq(api_key=key)
            result=client.chat.completions.create(model=os.getenv("GROQ_MODEL","llama-3.3-70b-versatile"),
                messages=[{"role":"system","content":"You are MediAssist AI. Give general medication-management education only. Never diagnose, prescribe, or change doses. For medical decisions advise a qualified clinician."},
                          {"role":"user","content":message}],max_tokens=300)
            return jsonify(response=result.choices[0].message.content,provider="Groq")
        except Exception:
            pass
    return jsonify(response="I can help explain app features such as adding medicines, setting reminders, tracking doses and viewing adherence. I cannot diagnose, prescribe, or advise dose changes. Please ask a qualified healthcare professional about personal medical decisions.",provider="Local fallback")

@api.get("/weather")
def weather():
    # Open-Meteo demo defaults; weather is informational and not medical advice.
    try:
        r=requests.get("https://api.open-meteo.com/v1/forecast",params={"latitude":19.076,"longitude":72.8777,"current":"temperature_2m"},timeout=8)
        r.raise_for_status(); return jsonify(r.json())
    except requests.RequestException: return jsonify(error="Weather service unavailable"),502
