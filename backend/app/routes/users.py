from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..extensions import db
from ..models import User

bp = Blueprint("users", __name__, url_prefix="/api/users")


def admin_required(fn):
    from functools import wraps

    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user_id = int(get_jwt_identity())
        user = db.session.get(User, user_id)
        if not user or user.role != "admin":
            return jsonify({"error": "Accès admin requis"}), 403
        return fn(*args, **kwargs)

    return wrapper


@bp.route("", methods=["GET"])
@jwt_required()
def list_users():
    users = User.query.order_by(User.full_name).all()
    return jsonify([u.to_dict() for u in users])


@bp.route("", methods=["POST"])
@admin_required
def create_user():
    data = request.get_json()
    required = ["email", "password", "full_name", "department"]
    for field in required:
        if not data.get(field):
            return jsonify({"error": f"Champ requis: {field}"}), 400

    if User.query.filter_by(email=data["email"]).first():
        return jsonify({"error": "Cet email existe déjà"}), 409

    user = User(
        email=data["email"],
        full_name=data["full_name"],
        role=data.get("role", "collaborator"),
        department=data["department"],
        phone_number=data.get("phone_number"),
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.commit()
    return jsonify(user.to_dict()), 201


@bp.route("/<int:user_id>", methods=["PUT"])
@admin_required
def update_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "Utilisateur non trouvé"}), 404

    data = request.get_json()
    if data.get("full_name"):
        user.full_name = data["full_name"]
    if data.get("email"):
        existing = User.query.filter_by(email=data["email"]).first()
        if existing and existing.id != user_id:
            return jsonify({"error": "Cet email existe déjà"}), 409
        user.email = data["email"]
    if data.get("role"):
        user.role = data["role"]
    if data.get("department"):
        user.department = data["department"]
    if data.get("password"):
        user.set_password(data["password"])
    if "is_active" in data:
        user.is_active = data["is_active"]
    if "phone_number" in data:
        user.phone_number = data["phone_number"] or None

    db.session.commit()
    return jsonify(user.to_dict())


@bp.route("/<int:user_id>", methods=["DELETE"])
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "Utilisateur non trouvé"}), 404

    user.is_active = False
    db.session.commit()
    return jsonify({"message": "Utilisateur désactivé"})
