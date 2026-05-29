from fastapi import FastAPI, File, UploadFile, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session
import pandas as pd
from io import BytesIO
from .database import get_db, init_db
from .models import Product, Sale, Payment

app = FastAPI(title="Business Dashboard API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


STOCK_ALIASES = {
    "product name": "product_name",
    "product": "product_name",
    "product_name": "product_name",
    "stock": "stock",
    "date": "date",
    "current stock": "current_stock",
    "current_stock": "current_stock",
    "purchase price": "purchase_price",
    "purchase_price": "purchase_price",
}

BILL_ALIASES = {
    "date": "date",
    "customer name": "customer_name",
    "customer": "customer_name",
    "product name": "product_name",
    "product": "product_name",
    "qty sold": "qty_sold",
    "qty": "qty_sold",
    "selling price": "selling_price",
    "selling_price": "selling_price",
    "amount received": "amount_received",
    "amount_received": "amount_received",
    "payment status": "payment_status",
    "payment_status": "payment_status",
}


def normalize_columns(columns, aliases):
    normalized = []
    for column in columns:
        key = str(column).strip().lower().replace(" ", "_")
        normalized.append(aliases.get(key, key))
    return normalized


def read_upload(file: UploadFile):
    content = file.file.read()
    if file.filename.endswith(".csv"):
        return pd.read_csv(BytesIO(content))
    return pd.read_excel(BytesIO(content), engine="openpyxl")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload/stock")
def upload_stock(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        df = read_upload(file)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read file: {exc}")

    df = df.copy()
    df.columns = normalize_columns(df.columns, STOCK_ALIASES)
    required = ["product_name", "stock", "date", "current_stock", "purchase_price"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing columns: {', '.join(missing)}")

    df["product_name"] = df["product_name"].fillna("Unknown Product").astype(str)
    df["stock"] = pd.to_numeric(df["stock"], errors="coerce").fillna(0).astype(int)
    df["current_stock"] = pd.to_numeric(df["current_stock"], errors="coerce").fillna(0).astype(int)
    df["purchase_price"] = pd.to_numeric(df["purchase_price"], errors="coerce").fillna(0.0)

    saved_count = 0
    for _, row in df.iterrows():
        existing = db.query(Product).filter(Product.product_name == row["product_name"]).first()
        if existing:
            existing.stock = int(row["stock"])
            existing.current_stock = int(row["current_stock"])
            existing.purchase_price = float(row["purchase_price"])
            existing.date = str(row["date"])
        else:
            db.add(Product(
                product_name=str(row["product_name"]),
                stock=int(row["stock"]),
                date=str(row["date"]),
                current_stock=int(row["current_stock"]),
                purchase_price=float(row["purchase_price"]),
            ))
        saved_count += 1
    db.commit()

    return {
        "message": "Stock data uploaded successfully",
        "rows": int(len(df)),
        "saved_count": saved_count,
        "preview": df.head(5).to_dict(orient="records"),
    }


@app.post("/upload/bill")
def upload_bill(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        df = read_upload(file)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read file: {exc}")

    df = df.copy()
    df.columns = normalize_columns(df.columns, BILL_ALIASES)
    required = ["date", "customer_name", "product_name", "qty_sold", "selling_price", "amount_received", "payment_status"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing columns: {', '.join(missing)}")

    df["customer_name"] = df["customer_name"].fillna("Walk-in Customer").astype(str)
    df["product_name"] = df["product_name"].fillna("Unknown Product").astype(str)
    df["qty_sold"] = pd.to_numeric(df["qty_sold"], errors="coerce").fillna(0).astype(int)
    df["selling_price"] = pd.to_numeric(df["selling_price"], errors="coerce").fillna(0.0)
    df["amount_received"] = pd.to_numeric(df["amount_received"], errors="coerce").fillna(0.0)
    df["payment_status"] = df["payment_status"].fillna("Pending").astype(str)

    saved_count = 0
    for _, row in df.iterrows():
        product = db.query(Product).filter(Product.product_name == row["product_name"]).first()
        sale = Sale(
            date=str(row["date"]),
            customer_name=str(row["customer_name"]),
            product_name=str(row["product_name"]),
            qty_sold=int(row["qty_sold"]),
            selling_price=float(row["selling_price"]),
            amount_received=float(row["amount_received"]),
            payment_status=str(row["payment_status"]),
            product_id=product.id if product else None,
        )
        db.add(sale)
        db.add(Payment(
            sale_id=sale.id,
            customer_name=str(row["customer_name"]),
            product_name=str(row["product_name"]),
            amount_received=float(row["amount_received"]),
            payment_status=str(row["payment_status"]),
        ))
        saved_count += 1
    db.commit()

    return {
        "message": "Bill data uploaded successfully",
        "rows": int(len(df)),
        "saved_count": saved_count,
        "preview": df.head(5).to_dict(orient="records"),
    }


@app.get("/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    products = db.query(Product).count()
    sales = db.query(Sale).count()
    payments = db.query(Payment).count()

    total_stock = db.query(func.coalesce(func.sum(Product.current_stock), 0)).scalar() or 0
    inventory_value = db.query(func.coalesce(func.sum(Product.current_stock * Product.purchase_price), 0)).scalar() or 0
    qty_sold = db.query(func.coalesce(func.sum(Sale.qty_sold), 0)).scalar() or 0
    revenue = db.query(func.coalesce(func.sum(Sale.selling_price), 0)).scalar() or 0
    received = db.query(func.coalesce(func.sum(Sale.amount_received), 0)).scalar() or 0
    pending_amount = db.query(func.coalesce(func.sum(Sale.selling_price - Sale.amount_received), 0)).scalar() or 0
    overdue_amount = (
        db.query(func.coalesce(func.sum(Sale.selling_price - Sale.amount_received), 0))
        .filter(Sale.payment_status.ilike("%overdue%"))
        .scalar()
        or 0
    )
    low_stock = db.query(Product).filter(Product.current_stock < 10).count()
    out_of_stock = db.query(Product).filter(Product.current_stock <= 0).count()
    customers = db.query(Sale.customer_name).distinct().count()

    best_product = (
        db.query(Sale.product_name, func.sum(Sale.qty_sold).label("units"))
        .group_by(Sale.product_name)
        .order_by(func.sum(Sale.qty_sold).desc())
        .first()
    )

    insights = []
    if low_stock:
        insights.append(f"{low_stock} product(s) are running low on stock and should be restocked soon.")
    if best_product:
        insights.append(f"{best_product.product_name} generated the strongest sales activity with {int(best_product.units)} units sold.")
    if revenue > 0:
        insights.append("Revenue is currently trending above the baseline, making this month a strong sales period.")
    if pending_amount > 0:
        insights.append(f"₹{pending_amount:,.0f} is still pending across current invoices and payment reminders should be sent.")

    return {
        "products": products,
        "sales": sales,
        "payments": payments,
        "revenue": round(float(revenue), 2),
        "received": round(float(received), 2),
        "pending": round(float(pending_amount), 2),
        "overdue": round(float(overdue_amount), 2),
        "stockQty": int(total_stock),
        "inventoryValue": round(float(inventory_value), 2),
        "qtySold": int(qty_sold),
        "customers": customers,
        "lowStock": low_stock,
        "outOfStock": out_of_stock,
        "bestProduct": best_product.product_name if best_product else "No data yet",
        "insights": insights,
    }
