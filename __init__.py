import os
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from werkzeug.security import generate_password_hash
from config import Config

db = SQLAlchemy()
jwt = JWTManager()

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    CORS(app, origins=os.getenv("FRONTEND_ORIGIN", "http://localhost:5173"))
    db.init_app(app)
    jwt.init_app(app)

    from .models import User
    from .routes import api
    app.register_blueprint(api, url_prefix="/api")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "Smart Medicine Reminder API"})

    with app.app_context():
        db.create_all()
        if not User.query.filter_by(email="vansh@123").first():
            db.session.add(User(username="Demo User", email="vansh@123",
                                password_hash=generate_password_hash("Password12345")))
            db.session.commit()
    return app
