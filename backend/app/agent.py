"""LangGraph intake workflow. AI output is advisory and never closes a complaint."""
import json, os, re
from typing import TypedDict
from langgraph.graph import StateGraph, END
from .schemas import ComplaintFields, RiskAssessment

class IntakeState(TypedDict, total=False):
    text: str
    extracted: dict
    fields: dict
    assessment: dict
    summary: str
    used_llm: bool

def demo_extract(text: str) -> dict:
    """Predictable extractor makes the demo usable without external credentials."""
    def pick(pattern, default=""):
        m = re.search(pattern, text, re.I)
        return m.group(1).strip(" .,:;") if m else default
    lowered = text.lower()
    complaint_type = "Packaging Defect" if any(x in lowered for x in ["blister", "pack", "seal", "carton"]) else "Product Quality"
    if any(x in lowered for x in ["particle", "contamination", "foreign"]): complaint_type = "Potential Contamination"
    product = pick(r"(?:in|product\s*[:\-]?)\s*([A-Za-z][A-Za-z ]+?(?:capsules?|tablets?|injection|suspension))(?=\s*(?:\d|batch|\.|$))")
    return {
        "customer_name": pick(r"(?:customer|from)\s*[:\-]?\s*([A-Za-z][A-Za-z &.-]{2,})") or pick(r"^([A-Za-z][A-Za-z &.-]{2,}?(?:Pharmacy|Hospital|Labs?))", ""),
        "product_name": product or pick(r"(?:product|medicine|drug)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9 .-]{2,})"),
        # Keep the reporter's stated unit rather than requiring an abbreviated one
        # (for example, both "500 mg" and "500 milligrams" are valid inputs).
        "product_strength_grade": pick(r"(\d+(?:\.\d+)?\s*(?:milligrams?|mg|micrograms?|mcg|grams?|g|%|IU))"),
        "batch_lot_number": pick(r"(?:batch|lot)(?:\s*(?:no|number))?\s*[:#\-]?\s*([A-Z0-9-]{3,})"),
        "manufacturing_date": pick(r"(?:mfg|manufactur(?:ing|ed))\s*(?:date)?\s*[:\-]?\s*((?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4})|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})"),
        "expiry_date": pick(r"(?:exp|expiry|expiration)\s*(?:date)?\s*[:\-]?\s*((?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4})|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})"),
        "quantity_affected": pick(r"((?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:capsules?|tablets?|vials?|packs?|bottles?|units?|kilograms?|kg|drums?)(?:\s*,?\s*(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*HDPE\s*drums?)?)"),
        "complaint_type": complaint_type,
        "complaint_date": "",
        "detailed_complaint_description": text[:900],
        "complaint_source": "Pharmacy" if "pharmacy" in lowered else ("Hospital" if "hospital" in lowered else ("Distributor" if "distributor" in lowered else "Customer Email")),
    }

def extract_with_llm(state: IntakeState):
    text = state["text"]
    key = os.getenv("GROQ_API_KEY")
    extracted = demo_extract(text)
    if not key:
        return {"extracted": extracted, "used_llm": False}
    try:
        from langchain_groq import ChatGroq
        llm = ChatGroq(model=os.getenv("GROQ_MODEL", "gemma2-9b-it"), temperature=0, api_key=key)
        prompt = """Extract a pharmaceutical customer complaint into JSON only. Keys: customer_name, product_name, product_strength_grade, batch_lot_number, manufacturing_date, expiry_date, quantity_affected, complaint_type, complaint_date, detailed_complaint_description, complaint_source. Use empty string when unknown. Do not invent facts.\n\nComplaint:\n""" + text
        raw = llm.invoke(prompt).content
        parsed = json.loads(re.search(r"\{.*\}", raw, re.S).group())
        extracted.update({k: v for k, v in parsed.items() if isinstance(v, str) and v})
        return {"extracted": extracted, "used_llm": True}
    except Exception:
        return {"extracted": extracted, "used_llm": False}

def validate(state: IntakeState):
    values = {**ComplaintFields().model_dump(), **state["extracted"]}
    text = state["text"].lower()
    severity = "Low"
    if any(w in text for w in ["patient", "injury", "adverse", "contamination", "foreign particle", "sterility"]): severity = "Critical"
    elif any(w in text for w in ["wrong", "missing", "cracked", "leak", "damaged", "dissolved", "discolor"]): severity = "High"
    values["initial_severity"] = severity
    values["priority"] = severity if severity in ["Critical", "High"] else "Medium"
    values["originating_site_block"] = "Manufacturing"
    if "blister" in text:
        values["impacted_non_product_materials"] = "Primary Packaging (Blister Pack)"
    elif "bottle" in text:
        values["impacted_non_product_materials"] = "Primary Packaging (Bottle)"
    elif any(x in text for x in ["carton", "label", "leaflet"]):
        values["impacted_non_product_materials"] = "Secondary Packaging"
    elif any(x in text for x in ["drum", "hdpe"]):
        values["impacted_non_product_materials"] = "Primary Packaging (HDPE Drum)"
    else:
        values["impacted_non_product_materials"] = "To be assessed"
    values["complaint_category"] = "Product Defect - Discoloration" if "discolor" in text else values["complaint_type"]
    # Preserve the source separately; the controlled QMS field receives a formal AI summary.
    subject = values.get("product_name") or "the reported product"
    strength = f" ({values['product_strength_grade']})" if values.get("product_strength_grade") else ""
    batch = f" from batch/lot {values['batch_lot_number']}" if values.get("batch_lot_number") else ""
    quantity = f" The reported affected quantity is {values['quantity_affected']}." if values.get("quantity_affected") else ""
    defect = "discoloration of capsules" if "discolor" in text else values["complaint_category"].lower()
    reporter = values.get("customer_name") or "The customer"
    values["detailed_complaint_description"] = f"{reporter} reported {defect} for {subject}{strength}{batch}. The complaint requires Quality Assurance review and product impact assessment.{quantity}"
    return {"fields": values}

def assess(state: IntakeState):
    fields = state["fields"]
    missing = [label for key, label in {"customer_name":"Customer name", "product_name":"Product name", "batch_lot_number":"Batch/Lot number", "detailed_complaint_description":"Detailed description"}.items() if not fields.get(key)]
    level = fields["initial_severity"]
    score = {"Low": 25, "Medium": 50, "High": 75, "Critical": 95}[level]
    actions = ["Preserve the original complaint and any sample/photographs.", "Quality Unit reviewer to verify extracted fields before triage."]
    if level in ("High", "Critical"): actions.insert(0, "Open an investigation and assess product/batch impact promptly.")
    if not fields.get("batch_lot_number"): actions.append("Request the batch/lot number from the customer.")
    assessment = {"risk_level": level, "score": score, "rationale": f"Risk is {level.lower()} based on reported complaint keywords; this is an AI triage recommendation.", "recommended_actions": actions, "completeness": round((4-len(missing))*25), "missing_fields": missing, "duplicate_hint": "Check recent complaints for the same product and batch before creating a CAPA."}
    fields["suggested_next_action"] = "Route to QA Investigation & Issue Replacement" if level in ("High", "Critical") else "Route to QA triage and request missing details"
    fields["initial_risk_assessment"] = assessment["rationale"]
    summary = f"{fields.get('complaint_type','Complaint')} reported for {fields.get('product_name') or 'an unspecified product'}" + (f", batch {fields['batch_lot_number']}" if fields.get('batch_lot_number') else "") + "."
    return {"assessment": assessment, "summary": summary}

def build_intake_graph():
    graph = StateGraph(IntakeState)
    graph.add_node("extract", extract_with_llm)
    graph.add_node("validate", validate)
    graph.add_node("assess", assess)
    graph.set_entry_point("extract")
    graph.add_edge("extract", "validate")
    graph.add_edge("validate", "assess")
    graph.add_edge("assess", END)
    return graph.compile()

intake_graph = build_intake_graph()

def analyze_complaint(text: str):
    result = intake_graph.invoke({"text": text})
    return ComplaintFields(**result["fields"]), RiskAssessment(**result["assessment"]), result["summary"], result["used_llm"]

def update_complaint(message: str, current: ComplaintFields):
    """LangGraph-assisted edit: preserve existing data and change only stated facts."""
    fields = current.model_dump()
    edits = demo_extract(message)
    explicit = {
        "batch_lot_number": r"(?:batch(?:\s+(?:number|no))?(?:\s+is|\s*[:#-]))\s*([A-Za-z0-9-]+)",
        "quantity_affected": r"(?:affected\s+quantity\s+(?:is|of)|quantity\s+(?:is|of))\s*((?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:capsules?|tablets?|kg|kilograms?|drums?|vials?|packs?)(?:\s*,?\s*(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*HDPE\s*drums?)?)",
        "manufacturing_date": r"(?:manufacturing|mfg)\s+date\s+(?:is|of)?\s*([A-Za-z]+\s+\d{4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        "expiry_date": r"(?:expiry|expiration|exp)\s+date\s+(?:is|of)?\s*([A-Za-z]+\s+\d{4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    }
    changed=[]
    for key, pattern in explicit.items():
        found=re.search(pattern, message, re.I)
        if found:
            fields[key]=found.group(1).strip(); changed.append(key)
    # A correction can contain several facts.  Apply every explicitly detected
    # value, while preserving fields that the message does not mention.
    for key in ("customer_name", "product_name", "product_strength_grade"):
        if edits.get(key) and fields.get(key) != edits[key]:
            fields[key] = edits[key]
            changed.append(key)
    text = fields.get("detailed_complaint_description", "") + " " + message
    fields["detailed_complaint_description"] = fields.get("detailed_complaint_description") or message
    values, assessment, summary, used_llm = analyze_complaint(text)
    merged = {**values.model_dump(), **fields}
    merged["initial_severity"] = values.initial_severity
    merged["priority"] = values.priority
    merged["suggested_next_action"] = values.suggested_next_action
    merged["initial_risk_assessment"] = values.initial_risk_assessment
    names={"batch_lot_number":"Batch / Lot Number","quantity_affected":"Affected Quantity","manufacturing_date":"Manufacturing Date","expiry_date":"Expiry Date"}
    reply = "Got it. I have updated " + (" and ".join(f"the {names.get(x,x.replace('_',' '))} to '{merged[x]}'" for x in changed) if changed else "the complaint details") + " in the form."
    return ComplaintFields(**merged), assessment, summary, used_llm, reply
