"""
Kuber AI Workflow – Digital Gold Investment Assistant
-----------------------------------------------------

This FastAPI backend emulates a simple gold investment workflow:
1. Users can be created with a balance.
2. A "Gold Assistant" answers queries and nudges investment.
3. Users can purchase gold with INR balance.
4. User profile & purchase history can be retrieved.

Author: Your Name
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import sqlite3
import datetime
import os
from typing import Optional, Dict, Any, List

# --------------------------- Config ---------------------------
DB_NAME = "database.db"
GOLD_RATE = 6000.0   # INR per gram (hardcoded for demo)

# Import our LLM helper
try:
    from llm import ask_llm
except ImportError:
    ask_llm = None

# --------------------------- Database Setup ---------------------------

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    # Users table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        balance REAL DEFAULT 0,
        gold_grams REAL DEFAULT 0
    )
    """)

    # Purchases table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS purchases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount_inr REAL NOT NULL,
        grams REAL NOT NULL,
        timestamp TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(user_id)
    )
    """)

    conn.commit()
    conn.close()

init_db()

# --------------------------- FastAPI App ---------------------------
app = FastAPI(title="Kuber AI Workflow - Gold Investment Assistant")

# --------------------------- Models ---------------------------
class UserCreate(BaseModel):
    name: str
    initial_deposit: Optional[float] = 0.0

class AssistantQuery(BaseModel):
    user_id: int
    query: str

class PurchaseRequest(BaseModel):
    user_id: int
    amount_inr: float

# --------------------------- Helpers ---------------------------
def fetch_user(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def record_purchase(user_id: int, amount: float, grams: float):
    conn = get_db()
    cur = conn.cursor()
    # update user balance and gold
    cur.execute("""
        UPDATE users
        SET balance = balance - ?, gold_grams = gold_grams + ?
        WHERE user_id = ?
    """, (amount, grams, user_id))
    # insert purchase record
    cur.execute("""
        INSERT INTO purchases (user_id, amount_inr, grams, timestamp)
        VALUES (?, ?, ?, ?)
    """, (user_id, amount, grams, datetime.datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()

def get_user_purchases(user_id: int) -> List[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM purchases WHERE user_id = ? ORDER BY id DESC", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# --------------------------- Endpoints ---------------------------

@app.get("/")
def root():
    return {"message": "Kuber AI Gold Workflow API is live. Visit /docs for API usage."}

@app.post("/create-user")
def create_user(req: UserCreate):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO users (name, balance, gold_grams) VALUES (?, ?, ?)",
                (req.name, req.initial_deposit, 0.0))
    user_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {"status": "success", "user_id": user_id, "name": req.name, "balance": req.initial_deposit}

@app.get("/get-user/{user_id}")
def get_user(user_id: int):
    user = fetch_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    purchases = get_user_purchases(user_id)
    return {"user": user, "purchases": purchases}

@app.post("/gold-assistant")
def gold_assistant(req: AssistantQuery):
    user = fetch_user(req.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    query = req.query.lower()
    gold_keywords = ["gold", "invest", "digital gold", "buy"]

    # ✅ If Groq LLM is available → use it
    if ask_llm and os.getenv("GROQ_API_KEY"):
        reply = ask_llm(req.query)
        return {"response": reply, "next_step": "/purchase-gold"}

    # Otherwise → fallback to rule-based assistant
    if not any(kw in query for kw in gold_keywords):
        return {"response": "Your question does not seem related to gold investment. Try asking about 'digital gold'."}

    facts = ("Gold is seen as a hedge against inflation and currency risk. "
             "It preserves value long-term, but prices may fluctuate short-term.")
    nudge = "Would you like to make a small test investment in digital gold (e.g., ₹10)?"

    return {"response": facts, "nudge": nudge, "next_step": "/purchase-gold"}

@app.post("/purchase-gold")
def purchase_gold(req: PurchaseRequest):
    user = fetch_user(req.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if req.amount_inr <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")
    if user["balance"] < req.amount_inr:
        raise HTTPException(status_code=400, detail=f"Insufficient balance. Available: {user['balance']}")

    grams = round(req.amount_inr / GOLD_RATE, 6)
    record_purchase(req.user_id, req.amount_inr, grams)

    updated_user = fetch_user(req.user_id)
    purchases = get_user_purchases(req.user_id)

    return {
        "status": "success",
        "message": f"Purchased gold worth ₹{req.amount_inr} ({grams} g).",
        "purchase": {"amount_inr": req.amount_inr, "grams": grams},
        "user": updated_user,
        "purchases": purchases
    }
