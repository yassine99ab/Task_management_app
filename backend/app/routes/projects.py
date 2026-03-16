from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..extensions import db
from ..models import Project, ProjectUpdate, User

bp = Blueprint("projects", __name__, url_prefix="/api/projects")


@bp.route("", methods=["GET"])
@jwt_required()
def list_projects():
    projects = Project.query.order_by(Project.created_at.desc()).all()
    return jsonify([p.to_dict() for p in projects])


@bp.route("", methods=["POST"])
@jwt_required()
def create_project():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if user.role != "admin":
        return jsonify({"error": "Accès admin requis"}), 403

    data = request.get_json()
    if not data.get("name"):
        return jsonify({"error": "Nom requis"}), 400

    project = Project(
        name=data["name"],
        description=data.get("description", ""),
        status=data.get("status", "active"),
        created_by=user_id,
    )
    db.session.add(project)
    db.session.commit()
    return jsonify(project.to_dict()), 201


@bp.route("/<int:project_id>", methods=["GET"])
@jwt_required()
def get_project(project_id):
    project = db.session.get(Project, project_id)
    if not project:
        return jsonify({"error": "Projet non trouvé"}), 404
    return jsonify(project.to_dict(include_updates=True))


@bp.route("/<int:project_id>/updates", methods=["POST"])
@jwt_required()
def add_update(project_id):
    user_id = int(get_jwt_identity())
    data = request.get_json()

    project = db.session.get(Project, project_id)
    if not project:
        return jsonify({"error": "Projet non trouvé"}), 404

    if not data.get("content"):
        return jsonify({"error": "Contenu requis"}), 400

    update = ProjectUpdate(
        project_id=project_id, user_id=user_id, content=data["content"]
    )
    db.session.add(update)
    db.session.commit()
    return jsonify(update.to_dict()), 201
