import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from pdf_report import build_pdf


def test_pdf_generated_from_fetched_result():
    payload = {
        "gstin": "33AAACC1206D1ZN", "demo_mode": False,
        "validation": {"decoded": {"pan": "AAACC1206D", "pan_holder_type": "Company", "state_name": "Tamil Nadu"}},
        "provider": {"credits_remaining": 90, "data": {
            "gstin": "33AAACC1206D1ZN", "legal_name": "CENTRAL WAREHOUSING CORPORATION",
            "status": "Active", "taxpayer_type": "Regular", "address": "Chennai",
            "pincode": "600015", "address_details": {"city": "Chennai", "state": "Tamil Nadu", "pincode": "600015"},
        }},
        "filing": {"kind": "returns", "fy": "2025-26", "items": [{"return_type": "GSTR-3B", "period": "042026", "status": "Filed"}]},
    }
    pdf = build_pdf(payload)
    assert pdf[:5] == b"%PDF-"
    assert len(pdf) > 1500


def test_pdf_demo_mode_labelled():
    pdf = build_pdf({"gstin": "00AAAAA0000A1ZT", "demo_mode": True,
                     "provider": {"test": True, "data": {"gstin": "00AAAAA0000A1ZT", "legal_name": "TEST", "status": "Active"}}})
    assert pdf[:5] == b"%PDF-"
