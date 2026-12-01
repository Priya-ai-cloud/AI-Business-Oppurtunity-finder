"""
Main Flask application for AI Business Opportunity Finder.
Handles authentication, dashboard analytics, Gemini AI analysis workflow,
and per-user analysis history management.
"""

import json
import os
import re
from urllib.parse import urlparse
from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)

from gemini_service import analyze_business_opportunity, get_demo_analysis
from models import Analysis, User, db

# Load environment variables from .env file
load_dotenv()

# Supported business departments with Bootstrap Icons and brief descriptions
DEPARTMENTS = [
    {
        "name": "Marketing",
        "icon": "bi-megaphone-fill",
        "description": "Campaign planning, copywriting, customer segmentation, and trend analysis.",
    },
    {
        "name": "Human Resources",
        "icon": "bi-people-fill",
        "description": "Recruitment screening, onboarding, employee engagement, and policy support.",
    },
    {
        "name": "Finance & Accounting",
        "icon": "bi-cash-stack",
        "description": "Invoice processing, expense categorization, budgeting, and anomaly checks.",
    },
    {
        "name": "Sales",
        "icon": "bi-graph-up-arrow",
        "description": "Lead scoring, sales forecasting, proposal drafting, and pipeline insights.",
    },
    {
        "name": "Customer Support",
        "icon": "bi-headset",
        "description": "Ticket triage, FAQ assistance, sentiment tracking, and response drafting.",
    },
    {
        "name": "Operations",
        "icon": "bi-gear-wide-connected",
        "description": "Scheduling, workflow bottlenecks, internal reporting, and resource allocation.",
    },
    {
        "name": "Production & Manufacturing",
        "icon": "bi-cpu-fill",
        "description": "Quality inspection, predictive maintenance, defect detection, and yield tracking.",
    },
    {
        "name": "Supply Chain Management",
        "icon": "bi-truck",
        "description": "Demand forecasting, inventory planning, supplier risk, and route optimization.",
    },
]

DEPARTMENT_NAMES = [dept["name"] for dept in DEPARTMENTS]
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_app() -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__, instance_relative_config=True)

    # Ensure instance folder exists for SQLite database storage
    os.makedirs(app.instance_path, exist_ok=True)

    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
    db_path = os.path.join(app.instance_path, "database.db")
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # Initialize database and login manager
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "login"
    login_manager.login_message = "Please log in to access this page."
    login_manager.login_message_category = "warning"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        """Load the authenticated user from SQLite by primary key."""
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Create database tables if they do not exist yet
    with app.app_context():
        db.create_all()

    register_routes(app)
    return app


def _is_safe_redirect(target: str) -> bool:
    """Verify redirect target stays within the current application host."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and not parsed.scheme


def register_routes(app: Flask) -> None:
    """Register all application routes and error handlers."""

    @app.route("/")
    def index():
        """Redirect visitors to Dashboard if logged in, otherwise to Login."""
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """Authenticate existing users with email and password."""
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        email = ""
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            if not email or not password:
                flash("Please enter both your email address and password.", "danger")
                return render_template("login.html", email=email)

            if not EMAIL_REGEX.match(email):
                flash("Please enter a valid email address.", "danger")
                return render_template("login.html", email=email)

            user = User.query.filter_by(email=email).first()
            if user and user.check_password(password):
                login_user(user)
                flash(f"Welcome back, {user.full_name}!", "success")
                next_page = request.args.get("next", "")
                if _is_safe_redirect(next_page):
                    return redirect(next_page)
                return redirect(url_for("dashboard"))

            flash("Invalid email or password. Please try again.", "danger")

        return render_template("login.html", email=email)

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        """Register a new user account with hashed password storage."""
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        form_data = {"full_name": "", "email": ""}

        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            form_data = {"full_name": full_name, "email": email}

            # Validate all registration inputs on the server
            if not full_name or not email or not password or not confirm_password:
                flash("All fields are required to create an account.", "danger")
                return render_template("signup.html", form_data=form_data)

            if len(full_name) < 2:
                flash("Full name must be at least 2 characters long.", "danger")
                return render_template("signup.html", form_data=form_data)

            if not EMAIL_REGEX.match(email):
                flash("Please provide a valid email address.", "danger")
                return render_template("signup.html", form_data=form_data)

            if len(password) < 6:
                flash("Password must be at least 6 characters long.", "danger")
                return render_template("signup.html", form_data=form_data)

            if password != confirm_password:
                flash("Passwords do not match. Please re-enter them.", "danger")
                return render_template("signup.html", form_data=form_data)

            existing_user = User.query.filter_by(email=email).first()
            if existing_user:
                flash("An account with this email already exists. Please log in.", "warning")
                return render_template("signup.html", form_data=form_data)

            # Create and save the new user with a securely hashed password
            new_user = User(full_name=full_name, email=email)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()

            flash("Account created successfully! Please log in to continue.", "success")
            return redirect(url_for("login"))

        return render_template("signup.html", form_data=form_data)

    @app.route("/logout")
    @login_required
    def logout():
        """Log out the current user and clear temporary session data."""
        session.pop("pending_analysis", None)
        logout_user()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        """Display user-specific AI opportunity statistics and business departments."""
        user_analyses = (
            Analysis.query.filter_by(user_id=current_user.id)
            .order_by(Analysis.created_at.desc())
            .all()
        )

        stats = {
            "total": len(user_analyses),
            "suitable": sum(1 for a in user_analyses if a.classification == "Suitable"),
            "partially_suitable": sum(
                1 for a in user_analyses if a.classification == "Partially Suitable"
            ),
            "unsuitable": sum(1 for a in user_analyses if a.classification == "Unsuitable"),
        }

        recent_analyses = [a.to_dict() for a in user_analyses[:5]]

        return render_template(
            "dashboard.html",
            stats=stats,
            departments=DEPARTMENTS,
            recent_analyses=recent_analyses,
        )

    @app.route("/analyzer", methods=["GET", "POST"])
    @login_required
    def analyzer():
        """Render and process the AI Business Opportunity Analyzer form."""
        selected_department = request.args.get("department", "").strip()
        if selected_department not in DEPARTMENT_NAMES:
            selected_department = ""

        form_data = {
            "department": selected_department,
            "business_activity": "",
            "business_problem": "",
            "current_process": "",
        }
        api_error = None
        show_demo_option = False

        if request.method == "POST":
            department = request.form.get("department", "").strip()
            business_activity = request.form.get("business_activity", "").strip()
            business_problem = request.form.get("business_problem", "").strip()
            current_process = request.form.get("current_process", "").strip()
            use_demo = request.form.get("use_demo") == "true"

            form_data = {
                "department": department,
                "business_activity": business_activity,
                "business_problem": business_problem,
                "current_process": current_process,
            }

            # Backend validation of form inputs
            if department not in DEPARTMENT_NAMES:
                flash("Please select a valid business department.", "danger")
                return render_template(
                    "analyzer.html",
                    departments=DEPARTMENTS,
                    form_data=form_data,
                    api_error=api_error,
                    show_demo_option=show_demo_option,
                )

            if len(business_activity) < 3:
                flash("Please enter a business activity (at least 3 characters).", "danger")
                return render_template(
                    "analyzer.html",
                    departments=DEPARTMENTS,
                    form_data=form_data,
                    api_error=api_error,
                    show_demo_option=show_demo_option,
                )

            if len(business_problem) < 10:
                flash("Please describe the business problem (at least 10 characters).", "danger")
                return render_template(
                    "analyzer.html",
                    departments=DEPARTMENTS,
                    form_data=form_data,
                    api_error=api_error,
                    show_demo_option=show_demo_option,
                )

            # Call live Gemini AI unless the user explicitly requested Demo Mode fallback
            if use_demo:
                result = get_demo_analysis(
                    department=department,
                    activity=business_activity,
                    problem=business_problem,
                    current_process=current_process,
                )
            else:
                result = analyze_business_opportunity(
                    department=department,
                    activity=business_activity,
                    problem=business_problem,
                    current_process=current_process,
                )

            if not result.get("success"):
                api_error = result.get("error", "Unable to complete AI analysis.")
                show_demo_option = bool(result.get("api_unavailable", False))
                return render_template(
                    "analyzer.html",
                    departments=DEPARTMENTS,
                    form_data=form_data,
                    api_error=api_error,
                    show_demo_option=show_demo_option,
                )

            # Save result temporarily in session so the user can review and click "Save Analysis"
            ai_data = result["data"]
            session["pending_analysis"] = {
                "department": department,
                "business_activity": business_activity,
                "business_problem": business_problem,
                "current_process": current_process,
                "classification": ai_data["classification"],
                "reason": ai_data["reason"],
                "recommended_capabilities": ai_data["recommended_capabilities"],
                "human_supervision": ai_data["human_supervision"],
                "risks_and_limitations": ai_data["risks_and_limitations"],
                "business_benefits": ai_data["business_benefits"],
                "implementation_suggestions": ai_data["implementation_suggestions"],
                "is_demo": bool(result.get("is_demo", False)),
            }

            return redirect(url_for("results"))

        return render_template(
            "analyzer.html",
            departments=DEPARTMENTS,
            form_data=form_data,
            api_error=api_error,
            show_demo_option=show_demo_option,
        )

    @app.route("/results")
    @login_required
    def results():
        """Display the newly generated AI analysis report before/when saving."""
        pending = session.get("pending_analysis")
        if not pending:
            flash("No pending analysis found. Start a new analysis below.", "warning")
            return redirect(url_for("analyzer"))

        return render_template(
            "results.html",
            analysis=pending,
            is_saved=False,
            is_demo=pending.get("is_demo", False),
        )

    @app.route("/save-analysis", methods=["POST"])
    @login_required
    def save_analysis():
        """Persist the pending analysis report into SQLite for the logged-in user."""
        pending = session.get("pending_analysis")
        if not pending:
            flash("No analysis available to save. Please run an analysis first.", "warning")
            return redirect(url_for("analyzer"))

        new_analysis = Analysis(
            user_id=current_user.id,
            department=pending["department"],
            business_activity=pending["business_activity"],
            business_problem=pending["business_problem"],
            current_process=pending.get("current_process", ""),
            classification=pending["classification"],
            reason=pending["reason"],
            recommended_capabilities=json.dumps(pending["recommended_capabilities"]),
            human_supervision=pending["human_supervision"],
            risks_and_limitations=pending["risks_and_limitations"],
            business_benefits=json.dumps(pending["business_benefits"]),
            implementation_suggestions=json.dumps(pending["implementation_suggestions"]),
        )

        db.session.add(new_analysis)
        db.session.commit()

        session.pop("pending_analysis", None)
        flash("Analysis saved to your history!", "success")
        return redirect(url_for("view_saved_result", analysis_id=new_analysis.id))

    @app.route("/results/<int:analysis_id>")
    @login_required
    def view_saved_result(analysis_id: int):
        """Display a previously saved analysis report owned by the logged-in user."""
        analysis = db.session.get(Analysis, analysis_id)
        if not analysis:
            abort(404)

        # Protect against unauthorized access to other users' analyses
        if analysis.user_id != current_user.id:
            abort(403)

        return render_template(
            "results.html",
            analysis=analysis.to_dict(),
            is_saved=True,
            is_demo=False,
        )

    @app.route("/history")
    @login_required
    def history():
        """Show the logged-in user's saved analysis history table."""
        classification_filter = request.args.get("classification", "").strip()
        department_filter = request.args.get("department", "").strip()

        query = Analysis.query.filter_by(user_id=current_user.id)

        if classification_filter in {"Suitable", "Partially Suitable", "Unsuitable"}:
            query = query.filter_by(classification=classification_filter)

        if department_filter in DEPARTMENT_NAMES:
            query = query.filter_by(department=department_filter)

        analyses = [a.to_dict() for a in query.order_by(Analysis.created_at.desc()).all()]

        return render_template(
            "history.html",
            analyses=analyses,
            departments=DEPARTMENT_NAMES,
            classification_filter=classification_filter,
            department_filter=department_filter,
        )

    @app.route("/history/delete/<int:analysis_id>", methods=["POST"])
    @login_required
    def delete_analysis(analysis_id: int):
        """Delete a saved analysis record belonging to the logged-in user."""
        analysis = db.session.get(Analysis, analysis_id)
        if not analysis:
            abort(404)

        # Protect against unauthorized deletion of another user's record
        if analysis.user_id != current_user.id:
            abort(403)

        db.session.delete(analysis)
        db.session.commit()
        flash("Analysis record deleted successfully.", "info")
        return redirect(url_for("history"))

    @app.errorhandler(403)
    def forbidden_error(_error):
        """Handle unauthorized access attempts cleanly."""
        flash("Access denied: you can only view or manage your own analyses.", "danger")
        return redirect(url_for("dashboard")), 403

    @app.errorhandler(404)
    def not_found_error(_error):
        """Handle missing pages or missing analysis records cleanly."""
        if current_user.is_authenticated:
            flash("The requested record or page was not found.", "warning")
            return redirect(url_for("dashboard")), 404
        return redirect(url_for("login")), 404


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
