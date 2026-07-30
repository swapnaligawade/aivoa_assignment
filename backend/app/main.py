from datetime import datetime
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .agent import analyze_complaint, update_complaint
from .database import Base, DATABASE_URL, SessionLocal, engine
from .models import Complaint
from .schemas import AnalyzeRequest, AnalyzeResponse, ComplaintCreate, ComplaintOut, ComplaintSaved, CopilotRequest, CopilotResponse

Base.metadata.create_all(bind=engine)
app = FastAPI(title="AIVOA Complaint Intelligence API")
app.add_middleware(
    CORSMiddleware,
    # Vite selects the next free port (for example 5174) when 5173 is occupied.
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)

def db_session():
    db = SessionLocal()
    try: yield db
    finally: db.close()

@app.get("/health")
def health(): return {"status": "ok"}

@app.post("/api/complaints/analyze", response_model=AnalyzeResponse)
def analyze(payload: AnalyzeRequest):
    fields, assessment, summary, used_llm = analyze_complaint(payload.text)
    return AnalyzeResponse(fields=fields, assessment=assessment, summary=summary, used_llm=used_llm)

@app.post("/api/copilot/message", response_model=CopilotResponse)
def copilot_message(payload: CopilotRequest):
    if payload.current_fields and any(payload.current_fields.model_dump().get(x) for x in ("product_name", "batch_lot_number", "customer_name")):
        fields, assessment, summary, used_llm, reply = update_complaint(payload.message, payload.current_fields)
        return CopilotResponse(fields=fields, assessment=assessment, summary=summary, used_llm=used_llm, reply=reply, mode="edit")
    fields, assessment, summary, used_llm = analyze_complaint(payload.message)
    return CopilotResponse(fields=fields, assessment=assessment, summary=summary, used_llm=used_llm, reply="Complaint parsed successfully. I’ve extracted the product details, mapped the batch information, and generated an initial risk assessment.", mode="intake")

@app.post("/api/complaints/upload", response_model=AnalyzeResponse)
async def upload(file: UploadFile):
    if file.size and file.size > 10 * 1024 * 1024: raise HTTPException(413, "Maximum file size is 10MB")
    content = await file.read()
    text = content.decode("utf-8", errors="ignore")
    if not text.strip(): raise HTTPException(422, "This demo accepts text-based documents. Paste the complaint text for scanned PDFs.")
    fields, assessment, summary, used_llm = analyze_complaint(text)
    return AnalyzeResponse(fields=fields, assessment=assessment, summary=summary, used_llm=used_llm)

@app.post("/api/complaints", response_model=ComplaintSaved, status_code=201)
def save(payload: ComplaintCreate, db: Session = Depends(db_session)):
    number = f"CC-{datetime.utcnow():%Y%m%d}-{datetime.utcnow().microsecond % 100000:05d}"
    item = Complaint(complaint_number=number, customer_name=payload.customer_name, complaint_source=payload.complaint_source, product_name=payload.product_name, product_strength_grade=payload.product_strength_grade, batch_lot_number=payload.batch_lot_number, manufacturing_date=payload.manufacturing_date, expiry_date=payload.expiry_date, quantity_affected=payload.quantity_affected, complaint_type=payload.complaint_type, complaint_date=payload.complaint_date, priority=payload.priority, initial_severity=payload.initial_severity, description=payload.detailed_complaint_description, raw_source=payload.raw_source)
    db.add(item); db.commit(); db.refresh(item)
    storage_location = f"SQLite database: {Path(DATABASE_URL.removeprefix('sqlite:///')).resolve()}" if DATABASE_URL.startswith("sqlite:///") else "PostgreSQL database configured by DATABASE_URL"
    return {**payload.model_dump(), "id": item.id, "complaint_number": number, "created_at": item.created_at, "storage_location": storage_location}

@app.get("/api/complaints", response_model=list[ComplaintOut])
def list_complaints(db: Session = Depends(db_session)):
    records = db.query(Complaint).order_by(Complaint.created_at.desc()).all()
    return [{"id":x.id,"complaint_number":x.complaint_number,"customer_name":x.customer_name,"complaint_source":x.complaint_source,"product_name":x.product_name,"product_strength_grade":x.product_strength_grade,"batch_lot_number":x.batch_lot_number,"manufacturing_date":x.manufacturing_date,"expiry_date":x.expiry_date,"quantity_affected":x.quantity_affected,"complaint_type":x.complaint_type,"complaint_date":x.complaint_date,"priority":x.priority,"initial_severity":x.initial_severity,"detailed_complaint_description":x.description,"raw_source":x.raw_source,"created_at":x.created_at} for x in records]
