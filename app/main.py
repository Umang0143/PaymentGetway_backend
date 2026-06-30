import os
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
from app.database import get_db_connection
 
# .env load karo
load_dotenv()
 
app = FastAPI()
 
 
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
 
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")
 
class InvoiceRequest(BaseModel):
    name: str
    email: str
    phone: str
    amount: int
    description: str
 
@app.post("/create-invoice")
def create_invoice(data: InvoiceRequest):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 1. SP Call: User Insert
        cursor.execute("{CALL sp_InsertUser (?, ?, ?)}", (data.name, data.email, data.phone))
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"User DB Error: {str(e)}")
 
    # 2. Razorpay API Request
    razorpay_url = "https://api.razorpay.com/v1/invoices"
    payload = {
        "type": "invoice",
        "description": data.description,
        "customer": {
            "name": data.name,
            "email": data.email,
            "contact": data.phone
        },
        "line_items": [
            {
                "name": data.description,
                "amount": data.amount * 100,
                "currency": "INR",
                "quantity": 1
            }
        ],
        "sms_notify": 1,
        "email_notify": 1
    }
 
    response = requests.post(
        razorpay_url,
        json=payload,
        auth=HTTPBasicAuth(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
    )
 
    if response.status_code != 200:
        raise HTTPException(status_code=400, detail="Razorpay Invoice Creation Failed")
 
    rzp_invoice = response.json()
 
    try:
        # 3. SP Call: Invoice Insert (Status: pending)
        cursor.execute(
            "{CALL sp_InsertInvoice (?, ?, ?, ?)}",
            (rzp_invoice['id'], data.amount, "pending", data.email)
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Invoice DB Error: {str(e)}")
    finally:
        conn.close()
 
    return {"invoice_url": rzp_invoice['short_url'], "invoice_id": rzp_invoice['id']}
 
 
@app.post("/razorpay-webhook")
async def razorpay_webhook(request: Request):
    data = await request.json()
    
    if data.get("event") == "invoice.paid":
        invoice_entity = data["payload"]["invoice"]["entity"]
        invoice_id = invoice_entity["id"]
        
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            # 4. SP Call: Status Update (Status: paid)
            cursor.execute("{CALL sp_UpdateInvoiceStatus (?, ?)}", (invoice_id, "paid"))
            conn.commit()
        except Exception as e:
            conn.rollback()
            return {"status": "failed", "error": str(e)}
        finally:
            conn.close()
            
        return {"status": "success"}
        
    return {"status": "ignored"}