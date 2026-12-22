"""JWT authentication helpers and route protection decorator."""

from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from bson import ObjectId
from flask import jsonify, request, g
from pymongo.errors import PyMongoError

from backend.config import Config
from backend.database import get_db


def create_token(user_id: str, email: str) -> str:
    """Create a signed JWT token for an authenticated user."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + timedelta(hours=Config.JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, Config.SECRET_KEY, algorithm="HS256")


def decode_token(token: str) -> dict:
    """Decode and validate a JWT token."""
    return jwt.decode(token, Config.SECRET_KEY, algorithms=["HS256"])


def token_required(fn):
    """Decorator that requires a valid Bearer JWT and attaches g.current_user."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        parts = auth_header.split()

        if len(parts) != 2 or parts[0].lower() != "bearer":
            return jsonify({"error": "Authentication required. Please log in."}), 401

        token = parts[1]
        try:
            payload = decode_token(token)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Your session has expired. Please log in again."}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid authentication token."}), 401

        user_id = payload.get("sub")
        if not user_id or not ObjectId.is_valid(user_id):
            return jsonify({"error": "Invalid user identity in token."}), 401

        try:
            user = get_db().users.find_one({"_id": ObjectId(user_id)})
        except PyMongoError:
            return jsonify({"error": "Database unavailable. Please ensure MongoDB is running."}), 503

        if not user:
            return jsonify({"error": "User account not found."}), 401

        g.current_user = user
        g.user_id = str(user["_id"])
        return fn(*args, **kwargs)

    return wrapper


def serialize_user(user: dict) -> dict:
    """Return a safe public representation of a user document (never includes password_hash)."""
    return {
        "id": str(user["_id"]),
        "full_name": user.get("full_name", ""),
        "email": user.get("email", ""),
        "pharmacy_name": user.get("pharmacy_name", ""),
        "role": user.get("role", "Pharmacist"),
        "phone": user.get("phone", ""),
        "created_at": user.get("created_at").isoformat() if user.get("created_at") else None,
    }
