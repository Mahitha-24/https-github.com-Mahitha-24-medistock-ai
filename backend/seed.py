"""CLI script to seed a demo account and realistic pharmacy data in MongoDB.

Usage:
    python backend/seed.py
    python backend/seed.py --email you@pharmacy.com   # Add missing sample data to an existing account

Demo credentials created when using default email (local development only):
    Email    : demo@medistock.ai
    Password : (passed via DEMO_PASSWORD env var, default: Demo@1234)
"""

import argparse
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from werkzeug.security import generate_password_hash
from backend.database import get_db, ping_db


def seed(target_email: str | None = None):
    ok, msg = ping_db()
    if not ok:
        print(f"[ERROR] {msg}")
        print("Make sure MongoDB is running locally before executing seed.py.")
        sys.exit(1)

    db = get_db()
    demo_email = (target_email or os.getenv("DEMO_EMAIL", "demo@medistock.ai")).strip().lower()
    demo_password = os.getenv("DEMO_PASSWORD", "Demo@1234")

    user = db.users.find_one({"email": demo_email})
    now = datetime.now(timezone.utc)

    if not user:
        res = db.users.insert_one({
            "full_name": "Dr. Priya Nair",
            "email": demo_email,
            "password_hash": generate_password_hash(demo_password),
            "pharmacy_name": "CarePlus Central Pharmacy",
            "role": "Lead Pharmacist",
            "phone": "+91-98765-43210",
            "created_at": now,
        })
        owner_id = str(res.inserted_id)
        print(f"[OK] Created user: {demo_email}")
    else:
        owner_id = str(user["_id"])
        print(f"[INFO] Seeding into existing user: {demo_email}")

    today = date.today()
    suppliers_data = [
        {
            "name": "Apex Pharma Distributors",
            "contact_person": "Rohan Sharma",
            "email": "orders@apexpharma.example",
            "phone": "+91-98201-44510",
            "address": "Plot 14, MIDC Industrial Estate, Mumbai",
            "lead_time_days": 2,
            "notes": "Primary supplier for antibiotics and analgesics.",
        },
        {
            "name": "MedCore Healthcare Supply",
            "contact_person": "Ananya Nair",
            "email": "supply@medcore.example",
            "phone": "+91-98450-33219",
            "address": "22 Peenya Tech Park, Bengaluru",
            "lead_time_days": 3,
            "notes": "Chronic care & cold-chain distributor.",
        },
        {
            "name": "LifeLine Biotech Labs",
            "contact_person": "Vikram Mehta",
            "email": "sales@lifelinebio.example",
            "phone": "+91-98111-77642",
            "address": "Sector 62, Noida, Delhi NCR",
            "lead_time_days": 4,
            "notes": "Vitamins, supplements, and emergency care stock.",
        },
        {
            "name": "Apollo MedSupply Pvt Ltd",
            "contact_person": "Karan Verma",
            "email": "orders@apollomedsupply.example",
            "phone": "+91-98200-11223",
            "address": "18 Industrial Hub, Hyderabad",
            "lead_time_days": 2,
            "notes": "Fast delivery for antibiotics & emergency stock.",
        },
    ]

    sup_map = {}
    sup_added = 0
    for s in suppliers_data:
        existing_sup = db.suppliers.find_one({"owner_id": owner_id, "name": s["name"]})
        if existing_sup:
            sup_map[s["name"]] = (str(existing_sup["_id"]), s["name"])
        else:
            r = db.suppliers.insert_one({
                **s,
                "owner_id": owner_id,
                "created_at": now,
                "updated_at": now,
            })
            sup_map[s["name"]] = (str(r.inserted_id), s["name"])
            sup_added += 1

    meds_data = [
        ("Amoxicillin 500mg", "Amoxicillin Trihydrate", "Antibiotics", "Cipla", "AMX-2026A", 18, "Strips", 85.00, 40, today + timedelta(days=240), "Apex Pharma Distributors", "A1"),
        ("Paracetamol 650mg", "Acetaminophen", "Analgesics", "GSK", "PCM-4410", 160, "Strips", 32.00, 50, today + timedelta(days=390), "Apex Pharma Distributors", "A2"),
        ("Azithromycin 500mg", "Azithromycin", "Antibiotics", "Sun Pharma", "AZI-8821", 0, "Strips", 120.00, 25, today + timedelta(days=180), "Apex Pharma Distributors", "A3"),
        ("Metformin 500mg", "Metformin HCl", "Diabetes", "USV Ltd", "MET-3302", 92, "Strips", 48.50, 35, today + timedelta(days=320), "MedCore Healthcare Supply", "B1"),
        ("Atorvastatin 20mg", "Atorvastatin Calcium", "Cardiovascular", "Dr. Reddy's", "ATV-7750", 22, "Strips", 145.00, 30, today + timedelta(days=21), "MedCore Healthcare Supply", "B2"),
        ("Salbutamol Inhaler", "Albuterol Sulfate", "Respiratory", "Cipla", "SLB-1098", 14, "Inhalers", 195.00, 20, today + timedelta(days=145), "MedCore Healthcare Supply", "C1"),
        ("Vitamin D3 60K", "Cholecalciferol", "Vitamins & Supplements", "Abbott", "VTD-5561", 75, "Packs", 110.00, 25, today + timedelta(days=290), "LifeLine Biotech Labs", "D1"),
        ("Omeprazole 20mg", "Omeprazole", "Gastrointestinal", "Zydus", "OMP-9012", 44, "Strips", 62.00, 30, today + timedelta(days=14), "LifeLine Biotech Labs", "C3"),
        ("Ibuprofen 400mg", "Ibuprofen", "Analgesics", "Abbott", "IBU-2219", 15, "Strips", 38.00, 30, today - timedelta(days=12), "Apex Pharma Distributors", "A4"),
        ("Antiseptic Solution 100ml", "Povidone-Iodine", "First Aid", "Win-Medicare", "ANT-6640", 54, "Bottles", 98.00, 15, today + timedelta(days=410), "LifeLine Biotech Labs", "E1"),
        ("Cefixime 200mg", "Cefixime", "Antibiotics", "Cipla", "CFX-2026B", 62, "Strips", 115.00, 30, date(2027, 8, 15), "Apollo MedSupply Pvt Ltd", "A5"),
        ("Insulin Glargine", "Insulin Glargine", "Diabetes", "Sanofi", "INS-4012", 8, "Vials", 540.00, 15, date(2027, 1, 12), "Apollo MedSupply Pvt Ltd", "C2"),
        ("Cetirizine 10mg", "Cetirizine HCl", "Respiratory", "Dr. Reddy's", "CTZ-9901", 120, "Strips", 24.00, 40, date(2027, 11, 30), "Apollo MedSupply Pvt Ltd", "B4"),
    ]

    med_by_batch = {}
    med_added = 0
    for name, generic, cat, mfr, batch, qty, unit, price, reorder, exp, sup_name, rack in meds_data:
        existing_med = db.medicines.find_one({"owner_id": owner_id, "batch_number": batch})
        if existing_med:
            med_by_batch[batch] = (str(existing_med["_id"]), name, batch, int(existing_med.get("quantity", qty)), price)
        else:
            sup_id, sname = sup_map[sup_name]
            res = db.medicines.insert_one({
                "owner_id": owner_id,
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
                "supplier_id": sup_id,
                "supplier_name": sname,
                "rack_location": rack,
                "notes": "Seeded sample record.",
                "created_at": now - timedelta(days=20),
                "updated_at": now,
            })
            med_by_batch[batch] = (str(res.inserted_id), name, batch, qty, price)
            med_added += 1

    tx_samples = [
        ("AMX-2026A", "out", 14, "Patient Dispensed", 6, "SEED-AMX-2026A-6"),
        ("PCM-4410", "in", 80, "Supplier Restock", 5, "SEED-PCM-4410-5"),
        ("PCM-4410", "out", 36, "Clinic Dispatch", 4, "SEED-PCM-4410-4"),
        ("ATV-7750", "out", 18, "Patient Dispensed", 3, "SEED-ATV-7750-3"),
        ("MET-3302", "in", 40, "Supplier Restock", 2, "SEED-MET-3302-2"),
        ("SLB-1098", "out", 11, "Hospital Ward Order", 2, "SEED-SLB-1098-2"),
        ("AMX-2026A", "out", 12, "Patient Dispensed", 1, "SEED-AMX-2026A-1"),
        ("VTD-5561", "in", 30, "Supplier Restock", 1, "SEED-VTD-5561-1"),
        ("AZI-8821", "out", 25, "Bulk Clinic Order", 0, "SEED-AZI-8821-0"),
        ("OMP-9012", "out", 16, "Patient Dispensed", 0, "SEED-OMP-9012-0"),
        ("CFX-2026B", "in", 50, "Supplier Restock", 0, "INV-2026-041"),
    ]

    tx_added = 0
    for batch, ttype, qty, reason, days_ago, ref in tx_samples:
        if db.transactions.find_one({"owner_id": owner_id, "reference": ref}):
            continue
        mid, mname, mbatch, cur_qty, price = med_by_batch[batch]
        db.transactions.insert_one({
            "owner_id": owner_id,
            "medicine_id": mid,
            "medicine_name": mname,
            "batch_number": mbatch,
            "type": ttype,
            "quantity": qty,
            "unit_price": price,
            "total_amount": round(qty * price, 2),
            "reason": reason,
            "reference": ref,
            "balance_after": cur_qty,
            "created_at": now - timedelta(days=days_ago, hours=days_ago % 4),
        })
        tx_added += 1

    print(f"[OK] Added {sup_added} supplier(s), {med_added} medicine(s), and {tx_added} transaction(s) for '{demo_email}'.")
    if not user:
        print(f"[INFO] Login with email '{demo_email}' and password from DEMO_PASSWORD (default: Demo@1234).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed sample MediStock AI data into MongoDB.")
    parser.add_argument("--email", help="Target account email (creates account if not found).")
    args = parser.parse_args()
    seed(args.email)
