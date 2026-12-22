"""Supplier CRUD routes."""

from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, request, g
from pymongo.errors import PyMongoError

from backend.auth_utils import token_required
from backend.database import get_db
from backend.validators import clean_str, is_valid_email, is_valid_object_id

suppliers_bp = Blueprint("suppliers", __name__, url_prefix="/api/suppliers")


def serialize_supplier(doc: dict, medicine_counts: dict | None = None) -> dict:
    sid = str(doc["_id"])
    return {
        "id": sid,
        "name": doc.get("name", ""),
        "contact_person": doc.get("contact_person", ""),
        "email": doc.get("email", ""),
        "phone": doc.get("phone", ""),
        "address": doc.get("address", ""),
        "lead_time_days": int(doc.get("lead_time_days", 3)),
        "notes": doc.get("notes", ""),
        "medicine_count": (medicine_counts or {}).get(sid, 0),
        "created_at": doc.get("created_at").isoformat() if doc.get("created_at") else None,
    }


def validate_supplier_payload(data: dict) -> tuple[dict | None, str | None]:
    name = clean_str(data.get("name"), 140)
    if len(name) < 2:
        return None, "Supplier name must be at least 2 characters."

    email = clean_str(data.get("email"), 160).lower()
    if email and not is_valid_email(email):
        return None, "Please enter a valid supplier email address."

    phone = clean_str(data.get("phone"), 40)
    if not phone:
        return None, "Supplier phone number is required."

    try:
        lead_time = int(data.get("lead_time_days", 3))
        if lead_time < 0 or lead_time > 180:
            return None, "Lead time must be between 0 and 180 days."
    except (TypeError, ValueError):
        return None, "Lead time must be a whole number of days."

    return {
        "name": name,
        "contact_person": clean_str(data.get("contact_person"), 120),
        "email": email,
        "phone": phone,
        "address": clean_str(data.get("address"), 240),
        "lead_time_days": lead_time,
        "notes": clean_str(data.get("notes"), 400),
    }, None


@suppliers_bp.route("", methods=["GET"])
@token_required
def list_suppliers():
    search = clean_str(request.args.get("search"), 100).lower()
    try:
        db = get_db()
        counts = {}
        for med in db.medicines.find({"owner_id": g.user_id}, {"supplier_id": 1}):
            sid = med.get("supplier_id")
            if sid:
                counts[sid] = counts.get(sid, 0) + 1

        docs = list(db.suppliers.find({"owner_id": g.user_id}).sort("name", 1))
        items = [serialize_supplier(doc, counts) for doc in docs]
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    if search:
        items = [
            s for s in items
            if search in s["name"].lower()
            or search in s["contact_person"].lower()
            or search in s["email"].lower()
            or search in s["phone"].lower()
        ]

    return jsonify({"suppliers": items, "count": len(items)}), 200


@suppliers_bp.route("", methods=["POST"])
@token_required
def create_supplier():
    data = request.get_json(silent=True) or {}
    cleaned, err = validate_supplier_payload(data)
    if err:
        return jsonify({"error": err}), 400

    now = datetime.now(timezone.utc)
    doc = {
        **cleaned,
        "owner_id": g.user_id,
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = get_db().suppliers.insert_one(doc)
        doc["_id"] = result.inserted_id
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({
        "message": f"Supplier '{cleaned['name']}' added successfully.",
        "supplier": serialize_supplier(doc),
    }), 201


@suppliers_bp.route("/<supplier_id>", methods=["PUT"])
@token_required
def update_supplier(supplier_id: str):
    if not is_valid_object_id(supplier_id):
        return jsonify({"error": "Invalid supplier ID."}), 400

    data = request.get_json(silent=True) or {}
    cleaned, err = validate_supplier_payload(data)
    if err:
        return jsonify({"error": err}), 400

    try:
        db = get_db()
        existing = db.suppliers.find_one({"_id": ObjectId(supplier_id), "owner_id": g.user_id})
        if not existing:
            return jsonify({"error": "Supplier not found."}), 404

        db.suppliers.update_one(
            {"_id": ObjectId(supplier_id)},
            {"$set": {**cleaned, "updated_at": datetime.now(timezone.utc)}},
        )
        # Keep cached supplier_name synced on medicines
        db.medicines.update_many(
            {"owner_id": g.user_id, "supplier_id": supplier_id},
            {"$set": {"supplier_name": cleaned["name"]}},
        )
        updated = db.suppliers.find_one({"_id": ObjectId(supplier_id)})
        count = db.medicines.count_documents({"owner_id": g.user_id, "supplier_id": supplier_id})
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({
        "message": f"Supplier '{cleaned['name']}' updated successfully.",
        "supplier": serialize_supplier(updated, {supplier_id: count}),
    }), 200


@suppliers_bp.route("/<supplier_id>", methods=["DELETE"])
@token_required
def delete_supplier(supplier_id: str):
    if not is_valid_object_id(supplier_id):
        return jsonify({"error": "Invalid supplier ID."}), 400

    try:
        db = get_db()
        deleted = db.suppliers.find_one_and_delete(
            {"_id": ObjectId(supplier_id), "owner_id": g.user_id}
        )
        if not deleted:
            return jsonify({"error": "Supplier not found."}), 404

        # Unlink from medicines safely without deleting the medicines
        db.medicines.update_many(
            {"owner_id": g.user_id, "supplier_id": supplier_id},
            {"$set": {"supplier_id": "", "supplier_name": ""}},
        )
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({"message": f"Supplier '{deleted.get('name', 'Supplier')}' deleted."}), 200
