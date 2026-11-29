import csv
from pathlib import Path
from models import IncomingInquiry


def load_inquiries_from_csv(file_path: str) -> tuple[list[IncomingInquiry], list[str]]:
    """Reads a CSV file and returns (valid_inquiries, parse_errors)."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")

    inquiries: list[IncomingInquiry] = []
    errors: list[str] = []

    with path.open(mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_num, row in enumerate(reader, start=2):
            try:
                inquiry = IncomingInquiry(
                    external_id=row["external_id"],
                    customer_name=row["customer_name"],
                    email=row["email"],
                    phone=row["phone"],
                    company_name=row["company_name"],
                    project_title=row["project_title"],
                    expected_revenue=float(row["expected_revenue"]),
                    notes=row.get("notes", ""),
                )
                inquiries.append(inquiry)
            except (ValueError, KeyError) as exc:
                ext_id = row.get("external_id", f"Row {line_num}")
                errors.append(f"Row {line_num} [{ext_id}]: {exc}")

    return inquiries, errors