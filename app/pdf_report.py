"""Generate a company-details PDF (fpdf2) from an already-fetched lookup.

Called with the lookup result the browser already has, so downloading a
PDF never re-calls the GST provider and never spends another credit.
"""
import textwrap
from datetime import datetime

from fpdf import FPDF

LABELS = [
    ("GSTIN", "gstin"), ("Legal name", "legal_name"), ("Trade name", "trade_name"),
    ("Status", "status"), ("Taxpayer type", "taxpayer_type"),
    ("Registration date", "registration_date"), ("Cancellation date", "cancellation_date"),
    ("State code", "state_code"), ("E-way bill block status", "block_status"),
    ("Constitution of business", "business_constitution"),
    ("Nature of business", "nature_of_business"),
    ("E-invoice enabled", "einvoice_status"),
    ("State jurisdiction", "state_jurisdiction"), ("Centre jurisdiction", "centre_jurisdiction"),
    ("Last updated (GSTN)", "last_updated"), ("City", "city"), ("Pincode", "pincode"),
]
ADDR_LABELS = [
    ("Building", "building_name"), ("Building number", "building_number"),
    ("Floor", "floor"), ("Street", "street"), ("Locality", "locality"),
    ("District", "district"), ("City", "city"), ("State", "state"),
    ("Landmark", "landmark"), ("Pincode", "pincode"),
]


def clean(value):
    """Core PDF fonts are latin-1; replace anything outside it cleanly."""
    if value is None:
        return "-"
    return str(value).encode("latin-1", "replace").decode("latin-1")


class Report(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, clean(f"GST Fetcher report  |  Page {self.page_no()}/{{nb}}"), align="C")


def build_pdf(payload):
    provider = payload.get("provider") or {}
    data = provider.get("data") or {}
    validation = payload.get("validation") or {}
    decoded = validation.get("decoded") or {}
    filing = payload.get("filing") or {}

    pdf = Report(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    w = pdf.epw

    def need(space=14):
        if pdf.get_y() + space > pdf.h - 18:
            pdf.add_page()

    def heading(text):
        need(12)
        pdf.set_font("helvetica", "B", 13)
        pdf.set_text_color(30, 41, 82)
        pdf.cell(0, 8, clean(text), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(37, 99, 235)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + w, pdf.get_y())
        pdf.ln(4)
        pdf.set_text_color(20, 20, 20)

    def kv(label, value):
        if value is None or value == "":
            return
        need(9)
        pdf.set_font("helvetica", "B", 10)
        pdf.set_fill_color(238, 242, 255)
        pdf.cell(52, 7, clean(label), border=1, fill=True)
        pdf.set_font("helvetica", "", 10)
        pdf.multi_cell(w - 52, 7, clean(value), border=1)
        pdf.ln(0.5)

    # Title block
    pdf.set_font("helvetica", "B", 20)
    pdf.set_text_color(30, 41, 82)
    pdf.cell(0, 10, "GST Company Details Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 20, 20)
    pdf.set_font("helvetica", "", 11)
    pdf.cell(0, 7, clean(data.get("legal_name") or payload.get("gstin") or "-"),
             new_x="LMARGIN", new_y="NEXT")
    mode = "DEMO / SAMPLE DATA - not a live lookup" if payload.get("demo_mode") else "Live GST network lookup (via gstinapi.in)"
    if provider.get("test"):
        mode += "  |  Sandbox/test record"
    meta = [f"Source: {mode}", f"Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}",
            f"GSTIN: {data.get('gstin') or payload.get('gstin') or '-'}"]
    if provider.get("credits_remaining") is not None:
        meta.append(f"Credits remaining after lookup: {provider.get('credits_remaining')}")
    if provider.get("response_ms") is not None:
        meta.append(f"Provider response time: {provider.get('response_ms')} ms")
    pdf.set_font("helvetica", "", 9)
    pdf.set_text_color(90, 90, 90)
    for line in meta:
        pdf.cell(0, 5, clean(line), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 20, 20)
    pdf.ln(3)

    heading("Registration details")
    for label, key in LABELS:
        kv(label, data.get(key))
    if decoded.get("pan"):
        kv("PAN (decoded from GSTIN)", decoded["pan"])
    if decoded.get("pan_holder_type"):
        kv("PAN holder type", decoded["pan_holder_type"])
    if decoded.get("state_name"):
        kv("State (decoded)", decoded["state_name"])

    heading("Registered address (principal place of business)")
    kv("Full address", data.get("address"))
    addr = data.get("address_details") or {}
    for label, key in ADDR_LABELS:
        kv(label, addr.get(key))

    extra_addrs = data.get("additional_addresses") or []
    if extra_addrs:
        heading(f"Additional places of business ({len(extra_addrs)})")
        for i, item in enumerate(extra_addrs, 1):
            pdf.set_font("helvetica", "B", 10)
            pdf.cell(0, 7, clean(f"Address {i}"), new_x="LMARGIN", new_y="NEXT")
            if isinstance(item, dict):
                for k, v in item.items():
                    kv(str(k).replace("_", " ").title(), " ".join(textwrap.wrap(clean(v), 90)) if v else v)
            else:
                pdf.set_font("helvetica", "", 10)
                pdf.multi_cell(0, 6, clean(item))
            pdf.ln(2)

    if filing:
        kind = filing.get("kind") or "filing"
        fy = filing.get("fy") or ""
        heading(f"{kind.title()} data" + (f" - FY {fy}" if fy else ""))
        items = filing.get("items") or []
        if isinstance(items, dict):
            for k, v in items.items():
                kv(str(k), v if not isinstance(v, (dict, list)) else str(v))
        elif isinstance(items, list):
            for i, item in enumerate(items, 1):
                if isinstance(item, dict):
                    pdf.set_font("helvetica", "B", 10)
                    pdf.cell(0, 7, clean(f"Record {i}"), new_x="LMARGIN", new_y="NEXT")
                    for k, v in item.items():
                        kv(str(k).replace("_", " ").title(), v)
                else:
                    pdf.set_font("helvetica", "", 10)
                    pdf.multi_cell(0, 6, clean(item))
                pdf.ln(1)
        if not items:
            pdf.set_font("helvetica", "", 10)
            pdf.cell(0, 7, "No records returned for this period.")

    pdf.ln(4)
    pdf.set_font("helvetica", "I", 8)
    pdf.set_text_color(110, 110, 110)
    pdf.multi_cell(0, 5, clean(
        "Generated by GST Fetcher from a live gstinapi.in lookup of the GST network. "
        "A valid GSTIN format/check digit alone does not prove registration; "
        "status above is as returned at lookup time. gstinapi.in is a private "
        "service, not affiliated with the Government of India or GSTN."))
    return bytes(pdf.output())
