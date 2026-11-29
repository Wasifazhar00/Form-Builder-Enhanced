from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


SUPPORTED_DATA = {".csv", ".xlsx", ".xlsm"}


def demo_master_frame() -> pd.DataFrame:
    """Return fictional example customers so the app can be tried without Excel."""
    return pd.DataFrame(
        [
            {
                "customer_name": "Ayesha Demo",
                "account_number": "000123456789",
                "cnic": "3520212345678",
                "mobile_number": "03001234567",
                "date_of_application": "15-03-2026",
                "initial_deposit": "25000",
                "savings_account": True,
                "current_account": False,
                "residential_address": "House 12, Sample Street",
                "city": "Lahore",
                "email_address": "ayesha@example.test",
                "signature_image": "",
            },
            {
                "customer_name": "Bilal Demo",
                "account_number": "000987654321",
                "cnic": "6110112345671",
                "mobile_number": "03111234567",
                "date_of_application": "20-03-2026",
                "initial_deposit": "50000",
                "savings_account": False,
                "current_account": True,
                "residential_address": "Flat 4, Example Road",
                "city": "Islamabad",
                "email_address": "bilal@example.test",
                "signature_image": "",
            },
        ]
    )


def create_starter_workbook(path: str | Path) -> Path:
    """Write a customer workbook with fictional rows and an instructions sheet."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    instructions = pd.DataFrame(
        {
            "Instructions": [
                "Replace the fictional rows on the Customers sheet with your own data.",
                "Keep the column headings unless you also change the matching field mappings.",
                "Keep account numbers, CNICs and mobile numbers as Text to preserve leading zeroes.",
                "For a signature, put the full local image path in the signature_image column.",
                "This workbook is a starter example; it contains no real customer information.",
            ]
        }
    )
    with pd.ExcelWriter(target, engine="openpyxl") as writer:
        demo_master_frame().to_excel(writer, sheet_name="Customers", index=False)
        instructions.to_excel(writer, sheet_name="Instructions", index=False)
    return target


def load_master_data(path: str | Path) -> pd.DataFrame:
    """Read a local CSV/Excel sheet. Values remain in memory; nothing is uploaded."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Master-data file does not exist: {source}")
    suffix = source.suffix.lower()
    if suffix not in SUPPORTED_DATA:
        raise ValueError(f"Unsupported master-data format: {suffix}")
    if suffix == ".csv":
        frame = pd.read_csv(source, dtype=object, keep_default_na=False)
    else:
        frame = pd.read_excel(source, dtype=object, keep_default_na=False)
    if frame.empty:
        raise ValueError("The selected master-data sheet contains no customer rows.")
    if len(frame.columns) == 0:
        raise ValueError("The selected master-data sheet has no columns.")
    frame.columns = [str(column).strip() for column in frame.columns]
    if any(not column for column in frame.columns):
        raise ValueError("Every master-data column must have a non-empty heading.")
    if len(set(frame.columns)) != len(frame.columns):
        raise ValueError("Master-data column headings must be unique.")
    frame = frame.astype(object)
    return frame.where(pd.notna(frame), "")


def record_from_row(frame: pd.DataFrame, row_index: int) -> dict[str, Any]:
    if row_index < 0 or row_index >= len(frame):
        raise IndexError(f"Customer row {row_index} is outside the loaded sheet.")
    return frame.iloc[row_index].to_dict()
