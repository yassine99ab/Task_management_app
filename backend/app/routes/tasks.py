from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..extensions import db
from ..models import Task, TaskAssignee, TaskComment, TaskHistory, User
from ..services.whatsapp import send_task_assignment_notification

bp = Blueprint("tasks", __name__, url_prefix="/api/tasks")


@bp.route("", methods=["GET"])
@jwt_required()
def list_tasks():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    status = request.args.get("status")
    project_id = request.args.get("project_id")

    if user.role == "admin":
        query = Task.query
    else:
        query = Task.query.filter(
            (Task.assignees.any(User.id == user_id)) | (Task.created_by == user_id)
        )

    if status:
        query = query.filter_by(status=status)
    if project_id:
        query = query.filter_by(project_id=int(project_id))

    tasks = query.order_by(Task.due_date.asc().nullslast(), Task.created_at.desc()).all()
    return jsonify([t.to_dict() for t in tasks])


@bp.route("/calendar", methods=["GET"])
@jwt_required()
def calendar_tasks():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if user.role == "admin":
        tasks = Task.query.all()
    else:
        tasks = Task.query.filter(
            (Task.assignees.any(User.id == user_id)) | (Task.created_by == user_id)
        ).all()

    status_colors = {
        "pending": "#9e9e9e",
        "in_progress": "#1976d2",
        "done": "#2e7d32",
    }

    events = []
    for t in tasks:
        events.append(
            {
                "id": str(t.id),
                "title": t.title,
                "start": t.start_date.isoformat() if t.start_date else (t.due_date.isoformat() if t.due_date else None),
                "end": t.due_date.isoformat() if t.due_date else None,
                "backgroundColor": status_colors.get(t.status, "#9e9e9e"),
                "borderColor": status_colors.get(t.status, "#9e9e9e"),
                "extendedProps": t.to_dict(),
            }
        )

    return jsonify([e for e in events if e["start"]])


@bp.route("/stats", methods=["GET"])
@jwt_required()
def task_stats():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if user.role == "admin":
        tasks = Task.query.all()
    else:
        tasks = Task.query.filter(
            (Task.assignees.any(User.id == user_id)) | (Task.created_by == user_id)
        ).all()

    total = len(tasks)
    done = sum(1 for t in tasks if t.status == "done")
    in_progress = sum(1 for t in tasks if t.status == "in_progress")
    pending = sum(1 for t in tasks if t.status == "pending")

    return jsonify(
        {
            "total": total,
            "done": done,
            "in_progress": in_progress,
            "pending": pending,
        }
    )


@bp.route("", methods=["POST"])
@jwt_required()
def create_task():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    data = request.get_json()

    if not data.get("title"):
        return jsonify({"error": "Titre requis"}), 400

    is_personal = data.get("is_personal", False)
    if user.role != "admin" and not is_personal:
        is_personal = True

    task = Task(
        title=data["title"],
        description=data.get("description", ""),
        status=data.get("status", "pending"),
        priority=data.get("priority", "medium"),
        start_date=datetime.strptime(data["start_date"], "%Y-%m-%d").date() if data.get("start_date") else None,
        due_date=datetime.strptime(data["due_date"], "%Y-%m-%d").date() if data.get("due_date") else None,
        created_by=user_id,
        project_id=data.get("project_id"),
        is_personal=is_personal,
    )
    db.session.add(task)
    db.session.flush()

    assignee_ids = data.get("assignee_ids", [])
    if is_personal and not assignee_ids:
        assignee_ids = [user_id]

    for aid in assignee_ids:
        db.session.add(TaskAssignee(task_id=task.id, user_id=aid))

    db.session.commit()

    for aid in assignee_ids:
        assignee = db.session.get(User, aid)
        if assignee:
            send_task_assignment_notification(assignee, task)

    return jsonify(task.to_dict()), 201


@bp.route("/<int:task_id>", methods=["PUT"])
@jwt_required()
def update_task(task_id):
    user_id = int(get_jwt_identity())
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({"error": "Tâche non trouvée"}), 404

    data = request.get_json()

    tracked_fields = ["title", "description", "status", "priority", "start_date", "due_date"]
    for field in tracked_fields:
        if field in data:
            old_val = str(getattr(task, field) or "")
            new_val = str(data[field] or "")
            if old_val != new_val:
                history = TaskHistory(
                    task_id=task.id,
                    user_id=user_id,
                    field_changed=field,
                    old_value=old_val,
                    new_value=new_val,
                )
                db.session.add(history)

    if "title" in data:
        task.title = data["title"]
    if "description" in data:
        task.description = data["description"]
    if "status" in data:
        task.status = data["status"]
    if "priority" in data:
        task.priority = data["priority"]
    if "start_date" in data:
        task.start_date = datetime.strptime(data["start_date"], "%Y-%m-%d").date() if data["start_date"] else None
    if "due_date" in data:
        task.due_date = datetime.strptime(data["due_date"], "%Y-%m-%d").date() if data["due_date"] else None
    if "project_id" in data:
        task.project_id = data["project_id"]

    newly_assigned_ids = []
    if "assignee_ids" in data:
        existing_ids = {a.user_id for a in TaskAssignee.query.filter_by(task_id=task.id).all()}
        TaskAssignee.query.filter_by(task_id=task.id).delete()
        for aid in data["assignee_ids"]:
            db.session.add(TaskAssignee(task_id=task.id, user_id=aid))
            if aid not in existing_ids:
                newly_assigned_ids.append(aid)

    db.session.commit()

    for aid in newly_assigned_ids:
        assignee = db.session.get(User, aid)
        if assignee:
            send_task_assignment_notification(assignee, task)

    return jsonify(task.to_dict())


@bp.route("/<int:task_id>/status", methods=["PUT"])
@jwt_required()
def update_status(task_id):
    user_id = int(get_jwt_identity())
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({"error": "Tâche non trouvée"}), 404

    data = request.get_json()
    new_status = data.get("status")
    if new_status not in ("pending", "in_progress", "done"):
        return jsonify({"error": "Statut invalide"}), 400

    old_status = task.status
    if old_status != new_status:
        history = TaskHistory(
            task_id=task.id,
            user_id=user_id,
            field_changed="status",
            old_value=old_status,
            new_value=new_status,
        )
        db.session.add(history)

    task.status = new_status
    db.session.commit()
    return jsonify(task.to_dict())


@bp.route("/<int:task_id>/comments", methods=["GET"])
@jwt_required()
def get_comments(task_id):
    comments = (
        TaskComment.query.filter_by(task_id=task_id)
        .order_by(TaskComment.created_at.asc())
        .all()
    )
    return jsonify([c.to_dict() for c in comments])


@bp.route("/<int:task_id>/comments", methods=["POST"])
@jwt_required()
def add_comment(task_id):
    user_id = int(get_jwt_identity())
    data = request.get_json()

    if not data.get("content"):
        return jsonify({"error": "Contenu requis"}), 400

    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({"error": "Tâche non trouvée"}), 404

    comment = TaskComment(
        task_id=task_id, user_id=user_id, content=data["content"]
    )
    db.session.add(comment)

    history = TaskHistory(
        task_id=task_id,
        user_id=user_id,
        field_changed="comment_added",
        old_value="",
        new_value=data["content"][:200],
    )
    db.session.add(history)

    db.session.commit()
    return jsonify(comment.to_dict()), 201


@bp.route("/<int:task_id>/history", methods=["GET"])
@jwt_required()
def get_history(task_id):
    history = (
        TaskHistory.query.filter_by(task_id=task_id)
        .order_by(TaskHistory.changed_at.desc())
        .all()
    )
    return jsonify([h.to_dict() for h in history])
