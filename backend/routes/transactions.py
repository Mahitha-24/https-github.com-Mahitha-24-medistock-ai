"""Stock transaction (In / Out) ledger routes."""

from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, request, g
from pymongo.errors import PyMongoError

from backend.auth_utils import token_required
from backend.database import get_db
from backend.validators import clean_str, is_valid_object_id, parse_positive_int

transactions_bp = Blueprint("transactions", __name__, url_prefix="/api/transactions")


def serialize_transaction(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "medicine_id": doc.get("medicine_id", ""),
        "medicine_name": doc.get("medicine_name", ""),
        "batch_number": doc.get("batch_number", ""),
        "type": doc.get("type", "in"),
        "quantity": int(doc.get("quantity", 0)),
        "unit_price": round(float(doc.get("unit_price", 0.0)), 2),
        "total_amount": round(float(doc.get("total_amount", 0.0)), 2),
        "reason": doc.get("reason", ""),
        "reference": doc.get("reference", ""),
        "balance_after": int(doc.get("balance_after", 0)),
        "created_at": doc.get("created_at").isoformat() if doc.get("created_at") else None,
    }


@transactions_bp.route("", methods=["GET"])
@token_required
def list_transactions():
    tx_type = clean_str(request.args.get("type"), 20).lower()
    search = clean_str(request.args.get("search"), 100).lower()
    try:
        limit = min(max(int(request.args.get("limit", 100)), 1), 500)
    except ValueError:
        limit = 100

    query = {"owner_id": g.user_id}
    if tx_type in ("in", "out"):
        query["type"] = tx_type

    try:
        cursor = get_db().transactions.find(query).sort("created_at", -1).limit(limit)
        items = [serialize_transaction(doc) for doc in cursor]
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    if search:
        items = [
            t for t in items
            if search in t["medicine_name"].lower()
            or search in t["batch_number"].lower()
            or search in t["reason"].lower()
            or search in t["reference"].lower()
        ]

    return jsonify({"transactions": items, "count": len(items)}), 200


@transactions_bp.route("", methods=["POST"])
@token_required
def create_transaction():
    data = request.get_json(silent=True) or {}
    medicine_id = clean_str(data.get("medicine_id"), 40)
    tx_type = clean_str(data.get("type"), 10).lower()
    reason = clean_str(data.get("reason"), 160)
    reference = clean_str(data.get("reference"), 80)

    if not is_valid_object_id(medicine_id):
        return jsonify({"error": "Please select a valid medicine."}), 400
    if tx_type not in ("in", "out"):
        return jsonify({"error": "Transaction type must be 'in' (restock) or 'out' (dispense)."}), 400

    qty, err = parse_positive_int(data.get("quantity"), "Quantity")
    if err:
        return jsonify({"error": err}), 400

    if not reason:
        reason = "Supplier Restock" if tx_type == "in" else "Patient Dispensed"

    try:
        db = get_db()
        med = db.medicines.find_one({"_id": ObjectId(medicine_id), "owner_id": g.user_id})
        if not med:
            return jsonify({"error": "Medicine not found."}), 404

        current_qty = int(med.get("quantity", 0))
        if tx_type == "out" and qty > current_qty:
            return jsonify({
                "error": f"Insufficient stock. Only {current_qty} {med.get('unit', 'units')} available."
            }), 400

        new_qty = current_qty + qty if tx_type == "in" else current_qty - qty
        unit_price = float(med.get("unit_price", 0.0))
        now = datetime.now(timezone.utc)

        db.medicines.update_one(
            {"_id": ObjectId(medicine_id)},
            {"$set": {"quantity": new_qty, "updated_at": now}},
        )

        tx_doc = {
            "owner_id": g.user_id,
            "medicine_id": medicine_id,
            "medicine_name": med.get("name", ""),
            "batch_number": med.get("batch_number", ""),
            "type": tx_type,
            "quantity": qty,
            "unit_price": round(unit_price, 2),
            "total_amount": round(qty * unit_price, 2),
            "reason": reason,
            "reference": reference or f"{'IN' if tx_type == 'in' else 'OUT'}-{now.strftime('%y%m%d%H%M')}",
            "balance_after": new_qty,
            "created_at": now,
        }
        result = db.transactions.insert_one(tx_doc)
        tx_doc["_id"] = result.inserted_id
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    verb = "added to" if tx_type == "in" else "dispensed from"
    return jsonify({
        "message": f"{qty} {med.get('unit', 'units')} {verb} {med.get('name', 'medicine')}.",
        "transaction": serialize_transaction(tx_doc),
        "new_balance": new_qty,
    }), 201
