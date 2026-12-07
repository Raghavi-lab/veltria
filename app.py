import os
from datetime import datetime, date
from io import BytesIO

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, abort, send_file, current_app
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from sqlalchemy import or_, func
from config import Config

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"
csrf = CSRFProtect(app)

ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "txt", "png", "jpg", "jpeg"}


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    organization = db.Column(db.String(150), default="")
    organization_type = db.Column(db.String(60), default="Other")
    role = db.Column(db.String(60), default="Member")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Handover(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    organization = db.Column(db.String(150), default="")
    department = db.Column(db.String(120), default="")
    outgoing_role = db.Column(db.String(120), default="")
    successor_email = db.Column(db.String(150), nullable=False, index=True)
    responsibilities = db.Column(db.Text, nullable=False)
    current_projects = db.Column(db.Text, default="")
    pending_work = db.Column(db.Text, default="")
    important_notes = db.Column(db.Text, default="")
    dependencies = db.Column(db.Text, default="")
    important_contacts = db.Column(db.Text, default="")
    procedures = db.Column(db.Text, default="")
    status = db.Column(db.String(40), default="Draft", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    owner = db.relationship("User", foreign_keys=[owner_id])
    tasks = db.relationship("Task", backref="handover", cascade="all, delete-orphan")
    resources = db.relationship("Resource", backref="handover", cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="handover", cascade="all, delete-orphan")


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, default="")
    deadline = db.Column(db.Date, nullable=True)
    priority = db.Column(db.String(20), default="Medium")
    completed = db.Column(db.Boolean, default=False)
    handover_id = db.Column(db.Integer, db.ForeignKey("handover.id"), nullable=False)


class Resource(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    resource_type = db.Column(db.String(40), default="Link")
    location = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text, default="")
    handover_id = db.Column(db.Integer, db.ForeignKey("handover.id"), nullable=False)


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    handover_id = db.Column(db.Integer, db.ForeignKey("handover.id"), nullable=False)
    author = db.relationship("User")


class Activity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(250), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    handover_id = db.Column(db.Integer, db.ForeignKey("handover.id"))
    user = db.relationship("User")


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.context_processor
def inject_globals():
    return {"current_year": datetime.utcnow().year}


def log_activity(action, handover_id=None):
    db.session.add(Activity(action=action, user_id=current_user.id, handover_id=handover_id))


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def accessible_handover(handover_id):
    handover = db.session.get(Handover, handover_id)
    if not handover:
        abort(404)
    if not (
        handover.owner_id == current_user.id
        or handover.successor_email.lower() == current_user.email.lower()
    ):
        abort(403)
    return handover


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        organization = request.form.get("organization", "").strip()
        org_type = request.form.get("organization_type", "Other")
        role = request.form.get("role", "Member")
        valid_types = {"Company", "College", "Technical Club", "NGO", "Startup", "Government Department", "Other"}
        if not name or not email or not password:
            flash("Please complete all required fields.", "danger")
        elif len(password) < 8:
            flash("Use a password with at least 8 characters.", "danger")
        elif org_type not in valid_types:
            flash("Choose a valid organization type.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            user = User(name=name, email=email, organization=organization, organization_type=org_type, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Your account is ready. Please sign in.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            flash("Welcome back to VELTRIA.", "success")
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Email or password was incorrect.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    owned = Handover.query.filter_by(owner_id=current_user.id).order_by(Handover.updated_at.desc()).all()
    received = Handover.query.filter(func.lower(Handover.successor_email) == current_user.email.lower()).order_by(Handover.updated_at.desc()).all()
    visible_ids = list({h.id for h in owned + received})
    tasks = Task.query.filter(Task.handover_id.in_(visible_ids)).all() if visible_ids else []
    activities = Activity.query.filter_by(user_id=current_user.id).order_by(Activity.created_at.desc()).limit(7).all()
    return render_template("dashboard.html", owned=owned, received=received, tasks=tasks, activities=activities)


@app.route("/handover/create", methods=["GET", "POST"])
@login_required
def create_handover():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        successor = request.form.get("successor_email", "").strip().lower()
        responsibilities = request.form.get("responsibilities", "").strip()
        if not title or not successor or not responsibilities:
            flash("Title, successor email and responsibilities are required.", "danger")
        elif successor == current_user.email.lower():
            flash("Choose another person as the successor.", "danger")
        else:
            h = Handover(
                title=title, organization=request.form.get("organization", "").strip(),
                department=request.form.get("department", "").strip(),
                outgoing_role=request.form.get("outgoing_role", "").strip(),
                successor_email=successor, responsibilities=responsibilities,
                current_projects=request.form.get("current_projects", "").strip(),
                pending_work=request.form.get("pending_work", "").strip(),
                important_notes=request.form.get("important_notes", "").strip(),
                dependencies=request.form.get("dependencies", "").strip(),
                important_contacts=request.form.get("important_contacts", "").strip(),
                procedures=request.form.get("procedures", "").strip(),
                owner_id=current_user.id
            )
            db.session.add(h)
            db.session.flush()
            log_activity("Created handover: " + title, h.id)
            db.session.commit()
            flash("Handover created. Add tasks and resources before submitting it.", "success")
            return redirect(url_for("handover_detail", handover_id=h.id))
    return render_template("create_handover.html")


@app.route("/handovers")
@login_required
def my_handovers():
    handovers = Handover.query.filter_by(owner_id=current_user.id).order_by(Handover.created_at.desc()).all()
    return render_template("handover_list.html", handovers=handovers, page_title="My handovers", page_note="Transfers you have prepared.")


@app.route("/received")
@login_required
def received_handovers():
    handovers = Handover.query.filter(func.lower(Handover.successor_email) == current_user.email.lower()).order_by(Handover.created_at.desc()).all()
    return render_template("handover_list.html", handovers=handovers, page_title="Received handovers", page_note="Knowledge and responsibilities waiting for your review.")


@app.route("/handover/<int:handover_id>")
@login_required
def handover_detail(handover_id):
    h = accessible_handover(handover_id)
    completed = sum(t.completed for t in h.tasks)
    total = len(h.tasks)
    progress = round(completed / total * 100) if total else 0
    checklist = {
        "Responsibilities": bool(h.responsibilities.strip()),
        "Current projects": bool(h.current_projects.strip()),
        "Pending work": bool(h.pending_work.strip()),
        "Important notes": bool(h.important_notes.strip()),
        "Dependencies": bool(h.dependencies.strip()),
        "Contacts": bool(h.important_contacts.strip()),
        "Procedures": bool(h.procedures.strip()),
        "At least one task": total > 0,
        "Knowledge resources": len(h.resources) > 0
    }
    score = round(sum(checklist.values()) / len(checklist) * 100)
    return render_template("handover_detail.html", h=h, checklist=checklist, score=score, progress=progress)


@app.route("/handover/<int:handover_id>/task", methods=["POST"])
@login_required
def add_task(handover_id):
    h = accessible_handover(handover_id)
    if h.owner_id != current_user.id or h.status not in ("Draft", "Changes Requested"):
        abort(403)
    title = request.form.get("title", "").strip()
    if not title:
        flash("Task title is required.", "danger")
    else:
        raw_date = request.form.get("deadline", "").strip()
        try:
            deadline = date.fromisoformat(raw_date) if raw_date else None
        except ValueError:
            deadline = None
        task = Task(title=title, description=request.form.get("description", "").strip(),
                    deadline=deadline, priority=request.form.get("priority", "Medium"),
                    handover_id=h.id)
        db.session.add(task)
        log_activity("Added task: " + title, h.id)
        db.session.commit()
        flash("Task added.", "success")
    return redirect(url_for("handover_detail", handover_id=h.id))


@app.route("/task/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_task(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        abort(404)
    h = accessible_handover(task.handover_id)
    task.completed = not task.completed
    log_activity("Updated task: " + task.title, h.id)
    db.session.commit()
    return redirect(url_for("handover_detail", handover_id=h.id))


@app.route("/handover/<int:handover_id>/resource", methods=["POST"])
@login_required
def add_resource(handover_id):
    h = accessible_handover(handover_id)
    if h.owner_id != current_user.id or h.status not in ("Draft", "Changes Requested"):
        abort(403)
    title = request.form.get("title", "").strip()
    location = request.form.get("location", "").strip()
    kind = request.form.get("resource_type", "Link")
    if not title or not location:
        flash("Resource name and URL/location are required.", "danger")
    else:
        db.session.add(Resource(title=title, location=location, resource_type=kind,
                                description=request.form.get("description", "").strip(), handover_id=h.id))
        log_activity("Added resource: " + title, h.id)
        db.session.commit()
        flash("Resource added.", "success")
    return redirect(url_for("handover_detail", handover_id=h.id))


@app.route("/handover/<int:handover_id>/upload", methods=["POST"])
@login_required
def upload_resource(handover_id):
    h = accessible_handover(handover_id)
    if h.owner_id != current_user.id or h.status not in ("Draft", "Changes Requested"):
        abort(403)
    file = request.files.get("file")
    if not file or not file.filename:
        flash("Choose a file first.", "warning")
    elif not allowed_file(file.filename):
        flash("That file type is not supported.", "danger")
    else:
        safe_name = secure_filename(file.filename)
        unique_name = f"h{h.id}_{int(datetime.utcnow().timestamp())}_{safe_name}"
        file.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
        db.session.add(Resource(title=safe_name, resource_type="File",
                                location=unique_name, description="Uploaded handover file", handover_id=h.id))
        log_activity("Uploaded resource: " + safe_name, h.id)
        db.session.commit()
        flash("File uploaded.", "success")
    return redirect(url_for("handover_detail", handover_id=h.id))


@app.route("/uploads/<path:filename>")
@login_required
def download_upload(filename):
    resource = Resource.query.filter_by(location=filename, resource_type="File").first_or_404()
    accessible_handover(resource.handover_id)
    return send_file(os.path.join(app.config["UPLOAD_FOLDER"], filename), as_attachment=True,
                     download_name=resource.title)


@app.route("/handover/<int:handover_id>/submit", methods=["POST"])
@login_required
def submit_handover(handover_id):
    h = accessible_handover(handover_id)
    if h.owner_id != current_user.id:
        abort(403)
    if h.status not in ("Draft", "Changes Requested"):
        flash("This handover cannot be submitted in its current status.", "warning")
    elif not all([h.responsibilities.strip(), h.pending_work.strip(), h.important_notes.strip(), h.dependencies.strip()]):
        flash("Complete responsibilities, pending work, important notes and dependencies first.", "warning")
    elif not h.tasks:
        flash("Add at least one task. If there is no pending task, add a task titled 'No pending tasks'.", "warning")
    else:
        h.status = "Submitted"
        log_activity("Submitted handover: " + h.title, h.id)
        db.session.commit()
        flash("Handover sent to the successor.", "success")
    return redirect(url_for("handover_detail", handover_id=h.id))


@app.route("/handover/<int:handover_id>/accept", methods=["POST"])
@login_required
def accept_handover(handover_id):
    h = accessible_handover(handover_id)
    if h.owner_id == current_user.id or h.successor_email.lower() != current_user.email.lower():
        abort(403)
    if h.status != "Submitted":
        flash("Only submitted handovers can be accepted.", "warning")
    else:
        h.status = "Accepted"
        log_activity("Accepted handover: " + h.title, h.id)
        db.session.commit()
        flash("Handover accepted. The transfer is recorded.", "success")
    return redirect(url_for("handover_detail", handover_id=h.id))


@app.route("/handover/<int:handover_id>/request-changes", methods=["POST"])
@login_required
def request_changes(handover_id):
    h = accessible_handover(handover_id)
    if h.owner_id == current_user.id or h.successor_email.lower() != current_user.email.lower():
        abort(403)
    message = request.form.get("message", "").strip()
    if h.status != "Submitted" or not message:
        flash("Enter feedback for a submitted handover.", "warning")
    else:
        h.status = "Changes Requested"
        db.session.add(Comment(message=message, user_id=current_user.id, handover_id=h.id))
        log_activity("Requested changes: " + h.title, h.id)
        db.session.commit()
        flash("Feedback sent to the handover owner.", "success")
    return redirect(url_for("handover_detail", handover_id=h.id))


@app.route("/handover/<int:handover_id>/comment", methods=["POST"])
@login_required
def add_comment(handover_id):
    h = accessible_handover(handover_id)
    message = request.form.get("message", "").strip()
    if message:
        db.session.add(Comment(message=message, user_id=current_user.id, handover_id=h.id))
        log_activity("Added a handover discussion note", h.id)
        db.session.commit()
        flash("Comment added.", "success")
    return redirect(url_for("handover_detail", handover_id=h.id))


@app.route("/knowledge")
@login_required
def knowledge_library():
    visible = Handover.query.filter(or_(
        Handover.owner_id == current_user.id,
        func.lower(Handover.successor_email) == current_user.email.lower()
    )).all()
    ids = [h.id for h in visible]
    resources = Resource.query.filter(Resource.handover_id.in_(ids)).all() if ids else []
    return render_template("knowledge_library.html", resources=resources)


@app.route("/activity")
@login_required
def activity_history():
    items = Activity.query.filter_by(user_id=current_user.id).order_by(Activity.created_at.desc()).all()
    return render_template("activity.html", items=items)


@app.route("/profile")
@login_required
def profile():
    return render_template("profile.html")


@app.route("/handover/<int:handover_id>/analysis", methods=["POST"])
@login_required
def analyze_handover(handover_id):
    h = accessible_handover(handover_id)
    content = f"""Review this organizational handover for missing or unclear information.
Title: {h.title}
Role: {h.outgoing_role}
Responsibilities: {h.responsibilities}
Projects: {h.current_projects}
Pending work: {h.pending_work}
Notes: {h.important_notes}
Dependencies: {h.dependencies}
Contacts: {h.important_contacts}
Procedures: {h.procedures}
Tasks: {', '.join(t.title for t in h.tasks)}
Resources: {', '.join(r.title for r in h.resources)}
Give concise sections: strengths, missing information, risks for continuity, and suggested next actions.
Do not invent facts. Clearly label assumptions."""
    result = None
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        try:
            from google import genai
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                contents=content
            )
            result = response.text
        except Exception:
            result = None
    if not result:
        gaps = []
        fields = {
            "Current projects": h.current_projects,
            "Pending work": h.pending_work,
            "Important notes": h.important_notes,
            "Dependencies": h.dependencies,
            "Important contacts": h.important_contacts,
            "Procedures": h.procedures
        }
        for label, value in fields.items():
            if not (value or "").strip():
                gaps.append(label)
        result = "VELTRIA completeness review\n\n"
        result += "Information provided: " + str(6 - len(gaps)) + " of 6 supporting knowledge areas.\n\n"
        result += "Potential gaps:\n" + ("\n".join("• " + g for g in gaps) if gaps else "• No empty supporting fields detected.")
        result += "\n\nSuggested checks:\n• Confirm task owners and realistic deadlines.\n• Verify that resource links are accessible to the successor.\n• Confirm dependencies and escalation contacts.\n• Ask the successor to review and raise questions before acceptance.\n\n"
        result += "This is a rule-based review. Add GEMINI_API_KEY to .env to enable AI-generated analysis."
    return render_template("analysis.html", h=h, result=result)


@app.route("/handover/<int:handover_id>/report")
@login_required
def handover_report(handover_id):
    h = accessible_handover(handover_id)
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm)
        styles = getSampleStyleSheet()
        story = [Paragraph("VELTRIA — Handover Report", styles["Title"]), Spacer(1, 10)]
        fields = [
            ("Handover", h.title), ("Organization", h.organization), ("Department", h.department),
            ("Outgoing role", h.outgoing_role), ("Successor", h.successor_email),
            ("Status", h.status), ("Responsibilities", h.responsibilities),
            ("Current projects", h.current_projects), ("Pending work", h.pending_work),
            ("Important notes", h.important_notes), ("Dependencies", h.dependencies),
            ("Important contacts", h.important_contacts), ("Procedures", h.procedures)
        ]
        for label, value in fields:
            story.append(Paragraph(f"<b>{label}</b>", styles["Heading3"]))
            story.append(Paragraph((value or "Not provided").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>"), styles["BodyText"]))
            story.append(Spacer(1, 5))
        story.append(Paragraph("Tasks", styles["Heading2"]))
        task_lines = [Paragraph(("☑ " if t.completed else "☐ ") + t.title, styles["BodyText"]) for t in h.tasks]
        story.extend(task_lines or [Paragraph("No tasks recorded.", styles["BodyText"])])
        doc.build(story)
        buffer.seek(0)
        return send_file(buffer, as_attachment=True, download_name=f"veltria-handover-{h.id}.pdf", mimetype="application/pdf")
    except Exception:
        flash("PDF generation is unavailable. Install reportlab using requirements.txt.", "warning")
        return redirect(url_for("handover_detail", handover_id=h.id))


@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="The page could not be found."), 404


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True)
