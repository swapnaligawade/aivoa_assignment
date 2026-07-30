from datetime import date, datetime
from pydantic import BaseModel, Field

class ComplaintFields(BaseModel):
    complaint_source: str = "Customer Email"
    customer_name: str = ""
    product_name: str = ""
    product_strength_grade: str = ""
    batch_lot_number: str = ""
    manufacturing_date: str = ""
    expiry_date: str = ""
    quantity_affected: str = ""
    complaint_type: str = "Other"
    complaint_date: str = ""
    detailed_complaint_description: str = ""
    initial_severity: str = "Medium"
    priority: str = "Medium"
    originating_site_block: str = ""
    impacted_non_product_materials: str = ""
    complaint_category: str = ""
    suggested_next_action: str = ""
    initial_risk_assessment: str = ""

class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=5, max_length=30000)
    filename: str | None = None

class CopilotRequest(BaseModel):
    message: str = Field(min_length=3, max_length=10000)
    current_fields: ComplaintFields | None = None

class RiskAssessment(BaseModel):
    risk_level: str
    score: int
    rationale: str
    recommended_actions: list[str]
    completeness: int
    missing_fields: list[str]
    duplicate_hint: str

class AnalyzeResponse(BaseModel):
    fields: ComplaintFields
    assessment: RiskAssessment
    summary: str
    used_llm: bool

class CopilotResponse(AnalyzeResponse):
    reply: str
    mode: str

class ComplaintCreate(ComplaintFields):
    raw_source: str = ""

class ComplaintOut(ComplaintCreate):
    id: int
    complaint_number: str
    created_at: datetime
    class Config:
        from_attributes = True

class ComplaintSaved(ComplaintOut):
    """A saved record plus the persistence target shown to the reviewer."""
    storage_location: str
