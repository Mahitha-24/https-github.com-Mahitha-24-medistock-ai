"""Dashboard analytics, alerts, smart AI reorder insights, and sample data loader."""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from flask import Blueprint, jsonify, g
from pymongo.errors import PyMongoError

from backend.auth_utils import token_required
from backend.database import get_db
from backend.routes.medicines import serialize_medicine
from backend.routes.transactions import serialize_transaction

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


def _build_insights(medicines: list[dict], out_by_med: dict[str, int]) -> list[dict]:
    """Generate rule-based smart reorder recommendations from stock velocity & expiry."""
    insights = []

    for m in medicines:
        qty = m["quantity"]
        reorder = max(m["reorder_level"], 1)
        out_30d = out_by_med.get(m["id"], 0)
        # Estimate average daily usage from last 30 days of stock-out, else fallback to reorder/15
        avg_daily = out_30d / 30.0 if out_30d > 0 else max(reorder / 15.0, 0.5)
        days_of_stock = round(qty / avg_daily, 1) if avg_daily > 0 else 999.0

        # Target 30 days of safety coverage
        target_stock = max(int(round(avg_daily * 30)), reorder * 2)
        recommended_qty = max(target_stock - qty, 0)

        urgency = None
        reason = ""

        if m["is_expired"]:
            urgency = "critical"
            reason = f"Batch expired {abs(m['days_to_expiry'])} day(s) ago. Quarantine and replace stock."
            recommended_qty = max(target_stock, reorder * 2)
        elif m["is_out_of_stock"]:
            urgency = "critical"
            reason = "Out of stock. Immediate replenishment required to avoid missed prescriptions."
        elif m["is_low_stock"] or days_of_stock <= 10:
            urgency = "high"
            reason = f"Only ~{days_of_stock} day(s) of stock left at current usage ({avg_daily:.1f}/day)."
        elif m["is_expiring_soon"]:
            urgency = "medium"
            reason = f"Expires in {m['days_to_expiry']} day(s). Prioritize dispensing and plan replacement."
        elif days_of_stock <= 21:
            urgency = "medium"
            reason = f"Projected to reach reorder threshold soon (~{days_of_stock} day(s) remaining)."

        if urgency:
            insights.append({
                "medicine_id": m["id"],
                "medicine_name": m["name"],
                "batch_number": m["batch_number"],
                "category": m["category"],
                "current_quantity": qty,
                "reorder_level": m["reorder_level"],
                "unit": m["unit"],
                "avg_daily_usage": round(avg_daily, 2),
                "days_of_stock": days_of_stock,
                "recommended_order_qty": recommended_qty,
                "estimated_cost": round(recommended_qty * m["unit_price"], 2),
                "supplier_name": m["supplier_name"] or "Unassigned",
                "urgency": urgency,
                "reason": reason,
                "expiry_date": m["expiry_date"],
            })

    rank = {"critical": 0, "high": 1, "medium": 2}
    insights.sort(key=lambda x: (rank.get(x["urgency"], 3), x["days_of_stock"]))
    return insights


@dashboard_bp.route("/summary", methods=["GET"])
@token_required
def get_summary():
    try:
        db = get_db()
        supplier_map = {
            str(s["_id"]): s.get("name", "")
            for s in db.suppliers.find({"owner_id": g.user_id}, {"name": 1})
        }
        med_docs = list(db.medicines.find({"owner_id": g.user_id}))
        medicines = [serialize_medicine(doc, supplier_map) for doc in med_docs]

        tx_docs = list(db.transactions.find({"owner_id": g.user_id}).sort("created_at", -1).limit(300))
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    total_skus = len(medicines)
    total_units = sum(m["quantity"] for m in medicines)
    total_value = round(sum(m["total_value"] for m in medicines), 2)
    low_stock_items = [m for m in medicines if m["is_low_stock"]]
    out_of_stock_items = [m for m in medicines if m["is_out_of_stock"]]
    expiring_soon_items = [m for m in medicines if m["is_expiring_soon"]]
    expired_items = [m for m in medicines if m["is_expired"]]
    value_at_risk = round(
        sum(m["total_value"] for m in expiring_soon_items)
        + sum(m["total_value"] for m in expired_items),
        2,
    )

    # Category breakdown
    category_totals = defaultdict(lambda: {"count": 0, "units": 0, "value": 0.0})
    for m in medicines:
        cat = category_totals[m["category"]]
        cat["count"] += 1
        cat["units"] += m["quantity"]
        cat["value"] = round(cat["value"] + m["total_value"], 2)

    category_breakdown = sorted(
        [{"category": k, **v} for k, v in category_totals.items()],
        key=lambda x: x["value"],
        reverse=True,
    )

    # Last 7 days stock flow + 30 day out-usage per medicine
    now = datetime.now(timezone.utc)
    thirty_days_ago = now - timedelta(days=30)
    out_by_med = defaultdict(int)

    day_keys = [(date.today() - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    flow_map = {dk: {"date": dk, "stock_in": 0, "stock_out": 0} for dk in day_keys}

    for tx in tx_docs:
        created = tx.get("created_at")
        if created is None:
            continue
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        qty = int(tx.get("quantity", 0))
        tx_type = tx.get("type", "in")

        if tx_type == "out" and created >= thirty_days_ago:
            out_by_med[tx.get("medicine_id", "")] += qty

        dk = created.date().isoformat()
        if dk in flow_map:
            if tx_type == "in":
                flow_map[dk]["stock_in"] += qty
            else:
                flow_map[dk]["stock_out"] += qty

    stock_flow = [flow_map[dk] for dk in day_keys]
    insights = _build_insights(medicines, out_by_med)

    return jsonify({
        "kpis": {
            "total_skus": total_skus,
            "total_units": total_units,
            "total_value": total_value,
            "supplier_count": len(supplier_map),
            "low_stock_count": len(low_stock_items),
            "out_of_stock_count": len(out_of_stock_items),
            "expiring_soon_count": len(expiring_soon_items),
            "expired_count": len(expired_items),
            "value_at_risk": value_at_risk,
            "alert_count": len(
                {m["id"] for m in (low_stock_items + out_of_stock_items + expiring_soon_items + expired_items)}
            ),
        },
        "category_breakdown": category_breakdown,
        "stock_flow": stock_flow,
        "recent_transactions": [serialize_transaction(t) for t in tx_docs[:8]],
        "alerts": {
            "low_stock": sorted(low_stock_items + out_of_stock_items, key=lambda x: x["quantity"]),
            "expiring_soon": sorted(expiring_soon_items, key=lambda x: x["days_to_expiry"]),
            "expired": sorted(expired_items, key=lambda x: x["days_to_expiry"]),
        },
        "insights": insights,
    }), 200


@dashboard_bp.route("/load-sample", methods=["POST"])
@token_required
def load_sample_data():
    """Populate realistic sample suppliers, medicines, and transactions for the current user."""
    try:
        db = get_db()
        existing_count = db.medicines.count_documents({"owner_id": g.user_id})
        if existing_count > 0:
            return jsonify({
                "error": "Your inventory already contains medicines. Delete existing items or register a new account to load fresh sample data."
            }), 409

        now = datetime.now(timezone.utc)
        today = date.today()

        sample_suppliers = [
            {
                "owner_id": g.user_id,
                "name": "Apex Pharma Distributors",
                "contact_person": "Rohan Sharma",
                "email": "orders@apexpharma.example",
                "phone": "+91-98201-44510",
                "address": "Plot 14, MIDC Industrial Estate, Mumbai",
                "lead_time_days": 2,
                "notes": "Primary supplier for antibiotics and analgesics.",
                "created_at": now,
                "updated_at": now,
            },
            {
                "owner_id": g.user_id,
                "name": "MedCore Healthcare Supply",
                "contact_person": "Ananya Nair",
                "email": "supply@medcore.example",
                "phone": "+91-98450-33219",
                "address": "22 Peenya Tech Park, Bengaluru",
                "lead_time_days": 3,
                "notes": "Reliable cold-chain & chronic care distributor.",
                "created_at": now,
                "updated_at": now,
            },
            {
                "owner_id": g.user_id,
                "name": "LifeLine Biotech Labs",
                "contact_person": "Vikram Mehta",
                "email": "sales@lifelinebio.example",
                "phone": "+91-98111-77642",
                "address": "Sector 62, Noida, Delhi NCR",
                "lead_time_days": 4,
                "notes": "Vitamins, supplements, and emergency care stock.",
                "created_at": now,
                "updated_at": now,
            },
            {
                "owner_id": g.user_id,
                "name": "Apollo MedSupply Pvt Ltd",
                "contact_person": "Karan Verma",
                "email": "orders@apollomedsupply.example",
                "phone": "+91-98200-11223",
                "address": "18 Industrial Hub, Hyderabad",
                "lead_time_days": 2,
                "notes": "Fast delivery for antibiotics & emergency stock.",
                "created_at": now,
                "updated_at": now,
            },
        ]

        sup_ids = []
        for s in sample_suppliers:
            res = db.suppliers.insert_one(s)
            sup_ids.append((str(res.inserted_id), s["name"]))

        sample_meds = [
            ("Amoxicillin 500mg", "Amoxicillin Trihydrate", "Antibiotics", "Cipla", "AMX-2026A", 18, "Strips", 85.00, 40, today + timedelta(days=240), sup_ids[0], "A1"),
            ("Paracetamol 650mg", "Acetaminophen", "Analgesics", "GSK", "PCM-4410", 160, "Strips", 32.00, 50, today + timedelta(days=390), sup_ids[0], "A2"),
            ("Azithromycin 500mg", "Azithromycin", "Antibiotics", "Sun Pharma", "AZI-8821", 0, "Strips", 120.00, 25, today + timedelta(days=180), sup_ids[0], "A3"),
            ("Metformin 500mg", "Metformin HCl", "Diabetes", "USV Ltd", "MET-3302", 92, "Strips", 48.50, 35, today + timedelta(days=320), sup_ids[1], "B1"),
            ("Atorvastatin 20mg", "Atorvastatin Calcium", "Cardiovascular", "Dr. Reddy's", "ATV-7750", 22, "Strips", 145.00, 30, today + timedelta(days=21), sup_ids[1], "B2"),
            ("Salbutamol Inhaler", "Albuterol Sulfate", "Respiratory", "Cipla", "SLB-1098", 14, "Inhalers", 195.00, 20, today + timedelta(days=145), sup_ids[1], "C1"),
            ("Vitamin D3 60K", "Cholecalciferol", "Vitamins & Supplements", "Abbott", "VTD-5561", 75, "Packs", 110.00, 25, today + timedelta(days=290), sup_ids[2], "D1"),
            ("Omeprazole 20mg", "Omeprazole", "Gastrointestinal", "Zydus", "OMP-9012", 44, "Strips", 62.00, 30, today + timedelta(days=14), sup_ids[2], "C3"),
            ("Ibuprofen 400mg", "Ibuprofen", "Analgesics", "Abbott", "IBU-2219", 15, "Strips", 38.00, 30, today - timedelta(days=12), sup_ids[0], "A4"),
            ("Antiseptic Solution 100ml", "Povidone-Iodine", "First Aid", "Win-Medicare", "ANT-6640", 54, "Bottles", 98.00, 15, today + timedelta(days=410), sup_ids[2], "E1"),
            ("Cefixime 200mg", "Cefixime", "Antibiotics", "Cipla", "CFX-2026B", 62, "Strips", 115.00, 30, date(2027, 8, 15), sup_ids[3], "A5"),
            ("Insulin Glargine", "Insulin Glargine", "Diabetes", "Sanofi", "INS-4012", 8, "Vials", 540.00, 15, date(2027, 1, 12), sup_ids[3], "C2"),
            ("Cetirizine 10mg", "Cetirizine HCl", "Respiratory", "Dr. Reddy's", "CTZ-9901", 120, "Strips", 24.00, 40, date(2027, 11, 30), sup_ids[3], "B4"),
        ]

        med_records = []
        for (
            name, generic, cat, mfr, batch, qty, unit, price, reorder, exp, sup, rack
        ) in sample_meds:
            doc = {
                "owner_id": g.user_id,
                "name": name,
                "generic_name": generic,
                "category": cat,
                "manufacturer": mfr,
                "batch_number": batch,
                "quantity": qty,
                "unit": unit,
                "unit_price": price,
                "reorder_level": reorder,
                "expiry_date": exp.isoformat(),
                "supplier_id": sup[0],
                "supplier_name": sup[1],
                "rack_location": rack,
                "notes": "Sample inventory item.",
                "created_at": now - timedelta(days=20),
                "updated_at": now,
            }
            res = db.medicines.insert_one(doc)
            med_records.append((str(res.inserted_id), name, batch, qty, price))

        # Generate realistic last-7-day transactions for charts & velocity
        sample_txs = [
            (med_records[0], "out", 14, "Patient Dispensed", 6, None),
            (med_records[1], "in", 80, "Supplier Restock", 5, None),
            (med_records[1], "out", 36, "Clinic Dispatch", 4, None),
            (med_records[4], "out", 18, "Patient Dispensed", 3, None),
            (med_records[3], "in", 40, "Supplier Restock", 2, None),
            (med_records[5], "out", 11, "Hospital Ward Order", 2, None),
            (med_records[0], "out", 12, "Patient Dispensed", 1, None),
            (med_records[6], "in", 30, "Supplier Restock", 1, None),
            (med_records[2], "out", 25, "Bulk Clinic Order", 0, None),
            (med_records[7], "out", 16, "Patient Dispensed", 0, None),
            (med_records[10], "in", 50, "Supplier Restock", 0, "INV-2026-041"),
        ]

        tx_docs = []
        for (mid, mname, batch, cur_qty, price), ttype, qty, reason, days_ago, ref in sample_txs:
            tx_docs.append({
                "owner_id": g.user_id,
                "medicine_id": mid,
                "medicine_name": mname,
                "batch_number": batch,
                "type": ttype,
                "quantity": qty,
                "unit_price": price,
                "total_amount": round(qty * price, 2),
                "reason": reason,
                "reference": ref or f"SMP-{batch}-{days_ago}",
                "balance_after": cur_qty,
                "created_at": now - timedelta(days=days_ago, hours=days_ago % 5),
            })

        if tx_docs:
            db.transactions.insert_many(tx_docs)
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 503

    return jsonify({
        "message": "Loaded 4 suppliers, 13 medicines, and 11 stock transactions!"
    }), 201
