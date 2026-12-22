"""Authentication routes: register, login, current user profile & update."""

from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, request, g
from pymongo.errors import DuplicateKeyError, PyMongoError
from werkzeug.security import check_password_hash, generate_password_hash

from backend.auth_utils import create_token, serialize_user, token_required
from backend.database import get_db
from backend.validators import clean_str, is_valid_email

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    full_name = clean_str(data.get("full_name"), 120)
    email = clean_str(data.get("email"), 160).lower()
    password = data.get("password") or ""
    pharmacy_name = clean_str(data.get("pharmacy_name"), 140) or "My Pharmacy"
    phone = clean_str(data.get("phone"), 30)

    errors = []
    if len(full_name) < 2:
        errors.append("Full name must be at least 2 characters.")
    if not is_valid_email(email):
        errors.append("Please enter a valid email address.")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters long.")

    if errors:
        return jsonify({"error": errors[0], "errors": errors}), 400

    user_doc = {
        "full_name": full_name,
        "email": email,
        "password_hash": generate_password_hash(password),
        "pharmacy_name": pharmacy_name,
        "role": "Pharmacist",
        "phone": phone,
        "created_at": datetime.now(timezone.utc),
    }

    try:
        db = get_db()
        if db.users.find_one({"email": email}):
            return jsonify({"error": "An account with this email already exists."}), 409

        result = db.users.insert_one(user_doc)
        user_doc["_id"] = result.inserted_id
    except DuplicateKeyError:
        return jsonify({"error": "An account with this email already exists."}), 409
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    token = create_token(str(user_doc["_id"]), email)
    return jsonify({
        "message": "Account created successfully.",
        "token": token,
        "user": serialize_user(user_doc),
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = clean_str(data.get("email"), 160).lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    try:
        user = get_db().users.find_one({"email": email})
    except PyMongoError as exc:
        return jsonify({"error": f"Database unavailable: {exc}"}), 503

    if not user or not check_password_hash(user.get("password_hash", ""), password):
        return jsonify({"error": "Invalid email or password."}), 401

    token = create_token(str(user["_id"]), user["email"])
    return jsonify({
        "message": "Login successful.",
        "token": token,
        "user": serialize_user(user),
    }), 200


@auth_bp.route("/me", methods=["GET"])
@token_required
def get_profile():
    return jsonify({"user": serialize_user(g.current_user)}), 200


@auth_bp.route("/me", methods=["PUT"])
@token_required
def update_profile():
    data = request.get_json(silent=True) or {}
    full_name = clean_str(data.get("full_name"), 120)
    pharmacy_name = clean_str(data.get("pharmacy_name"), 140)
    phone = clean_str(data.get("phone"), 30)
    role = clean_str(data.get("role"), 60) or g.current_user.get("role", "Pharmacist")

    if len(full_name) < 2:
        return jsonify({"error": "Full name must be at least 2 characters."}), 400

    updates = {
        "full_name": full_name,
        "pharmacy_name": pharmacy_name or "My Pharmacy",
        "phone": phone,
        "role": role,
        "updated_at": datetime.now(timezone.utc),
    }

    try:
        db = get_db()
        db.users.update_one({"_id": ObjectId(g.user_id)}, {"$set": updates})
        updated = db.users.find_one({"_id": ObjectId(g.user_id)})
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({
        "message": "Profile updated successfully.",
        "user": serialize_user(updated),
    }), 200
