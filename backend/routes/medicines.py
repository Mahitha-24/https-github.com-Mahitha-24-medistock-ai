"""Medicine inventory CRUD routes with search, category filtering & status computation."""

from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, request, g
from pymongo.errors import PyMongoError

from backend.auth_utils import token_required
from backend.database import get_db
from backend.validators import (
    VALID_CATEGORIES,
    VALID_UNITS,
    clean_str,
    compute_medicine_status,
    is_valid_object_id,
    parse_iso_date,
    parse_non_negative_float,
    parse_non_negative_int,
)

medicines_bp = Blueprint("medicines", __name__, url_prefix="/api/medicines")


def serialize_medicine(doc: dict, supplier_map: dict | None = None) -> dict:
    """Convert a MongoDB medicine document to JSON-safe dict with computed status."""
    quantity = int(doc.get("quantity", 0))
    reorder_level = int(doc.get("reorder_level", 10))
    unit_price = float(doc.get("unit_price", 0.0))
    expiry_date = doc.get("expiry_date", "")
    supplier_id = doc.get("supplier_id") or ""

    supplier_name = ""
    if supplier_map and supplier_id in supplier_map:
        supplier_name = supplier_map[supplier_id]
    elif doc.get("supplier_name"):
        supplier_name = doc["supplier_name"]

    computed = compute_medicine_status(quantity, reorder_level, expiry_date)

    return {
        "id": str(doc["_id"]),
        "name": doc.get("name", ""),
        "generic_name": doc.get("generic_name", ""),
        "category": doc.get("category", "Other"),
        "manufacturer": doc.get("manufacturer", ""),
        "batch_number": doc.get("batch_number", ""),
        "quantity": quantity,
        "unit": doc.get("unit", "Tablets"),
        "unit_price": round(unit_price, 2),
        "total_value": round(quantity * unit_price, 2),
        "reorder_level": reorder_level,
        "expiry_date": expiry_date,
        "supplier_id": supplier_id,
        "supplier_name": supplier_name,
        "rack_location": doc.get("rack_location", ""),
        "notes": doc.get("notes", ""),
        **computed,
        "created_at": doc.get("created_at").isoformat() if doc.get("created_at") else None,
        "updated_at": doc.get("updated_at").isoformat() if doc.get("updated_at") else None,
    }


def validate_medicine_payload(data: dict) -> tuple[dict | None, str | None]:
    """Validate and normalize incoming medicine create/update JSON."""
    name = clean_str(data.get("name"), 140)
    if len(name) < 2:
        return None, "Medicine name must be at least 2 characters."

    category = clean_str(data.get("category"), 60) or "Other"
    unit = clean_str(data.get("unit"), 40) or "Tablets"
    batch_number = clean_str(data.get("batch_number"), 60).upper()
    if not batch_number:
        return None, "Batch number is required."

    quantity, err = parse_non_negative_int(data.get("quantity", 0), "Quantity")
    if err:
        return None, err

    reorder_level, err = parse_non_negative_int(data.get("reorder_level", 20), "Reorder level")
    if err:
        return None, err

    unit_price, err = parse_non_negative_float(data.get("unit_price", 0), "Unit price")
    if err:
        return None, err

    expiry_date, err = parse_iso_date(data.get("expiry_date"), "Expiry date")
    if err:
        return None, err

    supplier_id = clean_str(data.get("supplier_id"), 40)
    if supplier_id and not is_valid_object_id(supplier_id):
        return None, "Invalid supplier selected."

    cleaned = {
        "name": name,
        "generic_name": clean_str(data.get("generic_name"), 140),
        "category": category if category in VALID_CATEGORIES else category,
        "manufacturer": clean_str(data.get("manufacturer"), 120),
        "batch_number": batch_number,
        "quantity": quantity,
        "unit": unit if unit in VALID_UNITS else unit,
        "unit_price": unit_price,
        "reorder_level": reorder_level,
        "expiry_date": expiry_date,
        "supplier_id": supplier_id,
        "rack_location": clean_str(data.get("rack_location"), 60),
        "notes": clean_str(data.get("notes"), 500),
    }
    return cleaned, None


def _get_supplier_map(db, owner_id: str) -> dict:
    return {
        str(s["_id"]): s.get("name", "")
        for s in db.suppliers.find({"owner_id": owner_id}, {"name": 1})
    }


@medicines_bp.route("", methods=["GET"])
@token_required
def list_medicines():
    search = clean_str(request.args.get("search"), 100).lower()
    category = clean_str(request.args.get("category"), 60)
    status_filter = clean_str(request.args.get("status"), 40)
    sort_by = clean_str(request.args.get("sort"), 40) or "name"

    sort_map = {
        "name": ("name", 1),
        "expiry": ("expiry_date", 1),
        "quantity_asc": ("quantity", 1),
        "quantity_desc": ("quantity", -1),
        "price_desc": ("unit_price", -1),
        "newest": ("created_at", -1),
    }
    sort_field, sort_dir = sort_map.get(sort_by, ("name", 1))

    query = {"owner_id": g.user_id}
    if category and category != "all":
        query["category"] = category

    try:
        db = get_db()
        supplier_map = _get_supplier_map(db, g.user_id)
        cursor = db.medicines.find(query).sort(sort_field, sort_dir)
        items = [serialize_medicine(doc, supplier_map) for doc in cursor]
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    if search:
        items = [
            m for m in items
            if search in m["name"].lower()
            or search in m["generic_name"].lower()
            or search in m["batch_number"].lower()
            or search in m["manufacturer"].lower()
            or search in m["supplier_name"].lower()
        ]

    if status_filter and status_filter != "all":
        sf = status_filter.lower()
        if sf == "low":
            items = [m for m in items if m["is_low_stock"] or m["is_out_of_stock"]]
        elif sf == "expiring":
            items = [m for m in items if m["is_expiring_soon"]]
        elif sf == "expired":
            items = [m for m in items if m["is_expired"]]
        elif sf == "out":
            items = [m for m in items if m["is_out_of_stock"]]
        elif sf == "in_stock":
            items = [m for m in items if m["status"] == "In Stock"]

    return jsonify({
        "medicines": items,
        "count": len(items),
        "categories": VALID_CATEGORIES,
        "units": VALID_UNITS,
    }), 200


@medicines_bp.route("/<medicine_id>", methods=["GET"])
@token_required
def get_medicine(medicine_id: str):
    if not is_valid_object_id(medicine_id):
        return jsonify({"error": "Invalid medicine ID."}), 400

    try:
        db = get_db()
        doc = db.medicines.find_one({"_id": ObjectId(medicine_id), "owner_id": g.user_id})
        if not doc:
            return jsonify({"error": "Medicine not found."}), 404
        supplier_map = _get_supplier_map(db, g.user_id)
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({"medicine": serialize_medicine(doc, supplier_map)}), 200


@medicines_bp.route("", methods=["POST"])
@token_required
def create_medicine():
    data = request.get_json(silent=True) or {}
    cleaned, err = validate_medicine_payload(data)
    if err:
        return jsonify({"error": err}), 400

    try:
        db = get_db()
        supplier_name = ""
        if cleaned["supplier_id"]:
            sup = db.suppliers.find_one(
                {"_id": ObjectId(cleaned["supplier_id"]), "owner_id": g.user_id}
            )
            if not sup:
                return jsonify({"error": "Selected supplier does not exist."}), 400
            supplier_name = sup.get("name", "")

        now = datetime.now(timezone.utc)
        doc = {
            **cleaned,
            "supplier_name": supplier_name,
            "owner_id": g.user_id,
            "created_at": now,
            "updated_at": now,
        }
        result = db.medicines.insert_one(doc)
        doc["_id"] = result.inserted_id

        # Record opening stock transaction when quantity > 0
        if cleaned["quantity"] > 0:
            db.transactions.insert_one({
                "owner_id": g.user_id,
                "medicine_id": str(result.inserted_id),
                "medicine_name": cleaned["name"],
                "batch_number": cleaned["batch_number"],
                "type": "in",
                "quantity": cleaned["quantity"],
                "unit_price": cleaned["unit_price"],
                "total_amount": round(cleaned["quantity"] * cleaned["unit_price"], 2),
                "reason": "Opening Stock",
                "reference": f"INIT-{cleaned['batch_number']}",
                "balance_after": cleaned["quantity"],
                "created_at": now,
            })

        supplier_map = _get_supplier_map(db, g.user_id)
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({
        "message": f"{cleaned['name']} added to inventory.",
        "medicine": serialize_medicine(doc, supplier_map),
    }), 201


@medicines_bp.route("/<medicine_id>", methods=["PUT"])
@token_required
def update_medicine(medicine_id: str):
    if not is_valid_object_id(medicine_id):
        return jsonify({"error": "Invalid medicine ID."}), 400

    data = request.get_json(silent=True) or {}
    cleaned, err = validate_medicine_payload(data)
    if err:
        return jsonify({"error": err}), 400

    try:
        db = get_db()
        existing = db.medicines.find_one({"_id": ObjectId(medicine_id), "owner_id": g.user_id})
        if not existing:
            return jsonify({"error": "Medicine not found."}), 404

        supplier_name = ""
        if cleaned["supplier_id"]:
            sup = db.suppliers.find_one(
                {"_id": ObjectId(cleaned["supplier_id"]), "owner_id": g.user_id}
            )
            if not sup:
                return jsonify({"error": "Selected supplier does not exist."}), 400
            supplier_name = sup.get("name", "")

        now = datetime.now(timezone.utc)
        updates = {
            **cleaned,
            "supplier_name": supplier_name,
            "updated_at": now,
        }
        db.medicines.update_one({"_id": ObjectId(medicine_id)}, {"$set": updates})

        # Log manual quantity adjustment if changed
        old_qty = int(existing.get("quantity", 0))
        new_qty = cleaned["quantity"]
        if new_qty != old_qty:
            diff = abs(new_qty - old_qty)
            tx_type = "in" if new_qty > old_qty else "out"
            db.transactions.insert_one({
                "owner_id": g.user_id,
                "medicine_id": medicine_id,
                "medicine_name": cleaned["name"],
                "batch_number": cleaned["batch_number"],
                "type": tx_type,
                "quantity": diff,
                "unit_price": cleaned["unit_price"],
                "total_amount": round(diff * cleaned["unit_price"], 2),
                "reason": "Manual Inventory Adjustment",
                "reference": f"ADJ-{cleaned['batch_number']}",
                "balance_after": new_qty,
                "created_at": now,
            })

        updated = db.medicines.find_one({"_id": ObjectId(medicine_id)})
        supplier_map = _get_supplier_map(db, g.user_id)
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({
        "message": f"{cleaned['name']} updated successfully.",
        "medicine": serialize_medicine(updated, supplier_map),
    }), 200


@medicines_bp.route("/<medicine_id>", methods=["DELETE"])
@token_required
def delete_medicine(medicine_id: str):
    if not is_valid_object_id(medicine_id):
        return jsonify({"error": "Invalid medicine ID."}), 400

    try:
        db = get_db()
        result = db.medicines.find_one_and_delete(
            {"_id": ObjectId(medicine_id), "owner_id": g.user_id}
        )
        if not result:
            return jsonify({"error": "Medicine not found."}), 404
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({"message": f"{result.get('name', 'Medicine')} deleted from inventory."}), 200
