"""
Database models for the AI Business Opportunity Finder application.
Uses Flask-SQLAlchemy for SQLite ORM and Flask-Login's UserMixin for authentication.
"""

import json
from datetime import datetime, timezone
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

# Initialize SQLAlchemy instance (bound to the Flask app in app.py)
db = SQLAlchemy()


class User(UserMixin, db.Model):
    """Represents a registered business manager account."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)

    # One-to-many relationship: one User can own many Analysis records
    analyses = db.relationship(
        "Analysis",
        backref="author",
        lazy=True,
        cascade="all, delete-orphan",
    )

    def set_password(self, password: str) -> None:
        """Hash and store the user's plain-text password securely."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plain-text password against the stored password hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.email}>"


class Analysis(db.Model):
    """Represents a saved AI business opportunity analysis report."""

    __tablename__ = "analyses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    # Input fields submitted by the user
    department = db.Column(db.String(100), nullable=False)
    business_activity = db.Column(db.String(255), nullable=False)
    business_problem = db.Column(db.Text, nullable=False)
    current_process = db.Column(db.Text, nullable=True)

    # Structured AI evaluation fields
    classification = db.Column(db.String(50), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    recommended_capabilities = db.Column(db.Text, nullable=False)  # JSON list of dicts
    human_supervision = db.Column(db.Text, nullable=False)
    risks_and_limitations = db.Column(db.Text, nullable=False)
    business_benefits = db.Column(db.Text, nullable=False)  # JSON list of strings
    implementation_suggestions = db.Column(db.Text, nullable=False)  # JSON list of strings

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict:
        """Convert the database record into a dictionary with parsed JSON fields."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "department": self.department,
            "business_activity": self.business_activity,
            "business_problem": self.business_problem,
            "current_process": self.current_process or "",
            "classification": self.classification,
            "reason": self.reason,
            "recommended_capabilities": self._safe_json_loads(self.recommended_capabilities, []),
            "human_supervision": self.human_supervision,
            "risks_and_limitations": self.risks_and_limitations,
            "business_benefits": self._safe_json_loads(self.business_benefits, []),
            "implementation_suggestions": self._safe_json_loads(self.implementation_suggestions, []),
            "created_at": self.created_at,
        }

    @staticmethod
    def _safe_json_loads(raw_value: str, fallback):
        """Safely parse JSON text stored in SQLite columns."""
        try:
            return json.loads(raw_value) if raw_value else fallback
        except (TypeError, json.JSONDecodeError):
            return fallback

    def __repr__(self) -> str:
        return f"<Analysis #{self.id} ({self.department}: {self.classification})>"
