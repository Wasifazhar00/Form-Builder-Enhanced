from pathlib import Path

import fitz

from formbuilder.detector import detect_fields

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "sample_application_form.pdf"


def test_text_layer_detector_proposes_reviewable_boxes_with_confidence() -> None:
    fields, messages = detect_fields(SAMPLE)
    assert fields
    assert any(field["data_key"] == "customer_name" for field in fields)
    assert all(0.0 <= float(field["confidence"]) <= 1.0 for field in fields)
    assert any(field["detection_source"] == "PDF text layer" for field in fields)
    assert all(field["rect"][3] - field["rect"][1] >= 8 for field in fields)
    assert any("Detection created suggestions only" in message for message in messages)
    # The long disclaimer/footer mentioning signature should not be mistaken for a field.
    assert not any(field["page"] == 1 and field["rect"][1] > 700 for field in fields)


def test_detector_finds_common_banking_labels_in_a_simple_pdf(tmp_path: Path) -> None:
    pdf_path = tmp_path / "bank-labels.pdf"
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_text((40, 100), "Applicant Name:")
    page.insert_text((40, 160), "CNIC No:")
    page.insert_text((40, 220), "Mobile Number:")
    page.insert_text((40, 280), "Account Number:")
    document.save(pdf_path)
    document.close()

    fields, _ = detect_fields(pdf_path)
    keys = {field["data_key"] for field in fields}
    assert {"customer_name", "cnic", "mobile_number", "account_number"} <= keys
    assert all(field["rect"][2] > field["rect"][0] for field in fields)
