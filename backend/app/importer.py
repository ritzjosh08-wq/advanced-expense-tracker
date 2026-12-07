"""Turn bank and finance-software exports into expense rows.

Supported files (``parse_file`` picks the reader from the content and file name):

* CSV  - bank statement exports (this section)
* QIF  - Quicken Interchange Format, exported by Quicken and Microsoft Money
         (files named .mif are read as QIF too)
* OFX / QFX - Open Financial Exchange, the other Microsoft Money / Quicken export
* PDF  - bank statements with a text layer (not scanned images)

CSV: banks export CSVs with different column names, date formats and sign conventions,
so the parser looks for the columns it needs by name:

* date        - "Date", "Transaction Date", "Posted Date", ...
* amount      - a single "Amount"/"Value" column, or separate "Debit"/"Money Out"
                (spending) and "Credit"/"Money In" (income) columns
* description - "Description", "Memo", "Payee", "Merchant", "Name", ...
* category    - optional "Category" column

With a single signed amount column, negative values are spending and positive values
are income (skipped). If every amount is positive, they are all treated as spending.
"""

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_ROWS = 5000

DATE_COLUMNS = {
    "date", "transaction date", "posted date", "posting date", "completed date",
    "value date", "booking date", "trans date", "started date",
}
AMOUNT_COLUMNS = {"amount", "value", "transaction amount", "amount (gbp)", "amount gbp"}
DEBIT_COLUMNS = {"debit", "debit amount", "money out", "paid out", "withdrawal", "withdrawals", "out"}
CREDIT_COLUMNS = {"credit", "credit amount", "money in", "paid in", "deposit", "deposits", "in"}
NOTE_COLUMNS = {
    "description", "note", "notes", "memo", "details", "narrative", "payee", "merchant",
    "name", "reference", "transaction description", "counter party", "counterparty",
}
CATEGORY_COLUMNS = {"category", "type of spending", "spending category"}

# Day-first formats come before month-first ones: this app is UK-centric (£).
DATE_FORMATS = (
    "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%Y/%m/%d",
    "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%b %d, %Y", "%m/%d/%Y",
)


class ImportFileError(ValueError):
    """The file as a whole cannot be imported (wrong type, no usable columns...)."""


@dataclass
class ParsedRow:
    row: int  # 1-based line number in the file, counting the header as line 1
    expense_date: date
    amount: Decimal
    note: str | None
    category: str | None


@dataclass
class SkippedRow:
    row: int
    reason: str


def _normalise(header: str) -> str:
    return re.sub(r"\s+", " ", header.strip().lower().replace("_", " "))


def _find(headers: list[str], names: set[str]) -> int | None:
    for index, header in enumerate(headers):
        if _normalise(header) in names:
            return index
    return None


def parse_date(text: str) -> date | None:
    text = text.strip()
    if not text:
        return None
    # Some banks append a time: "2026-12-01 14:03:22" or "2026-12-01T14:03".
    candidate = re.split(r"[ T](?=\d{1,2}:)", text)[0]
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(text: str) -> Decimal | None:
    text = text.strip()
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")")
    cleaned = re.sub(r"[£$€,\s()]", "", text)
    if cleaned.upper().endswith("DR"):
        negative, cleaned = True, cleaned[:-2]
    elif cleaned.upper().endswith("CR"):
        cleaned = cleaned[:-2]
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    return -value if negative else value


def decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ImportFileError("Could not read the file's text encoding.")


def parse_csv(raw: bytes) -> tuple[list[ParsedRow], list[SkippedRow]]:
    text = decode(raw)
    if not text.strip():
        raise ImportFileError("The file is empty.")

    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))

    headers = rows[0] if rows else []
    date_col = _find(headers, DATE_COLUMNS)
    amount_col = _find(headers, AMOUNT_COLUMNS)
    debit_col = _find(headers, DEBIT_COLUMNS)
    credit_col = _find(headers, CREDIT_COLUMNS)
    note_col = _find(headers, NOTE_COLUMNS)
    category_col = _find(headers, CATEGORY_COLUMNS)

    if date_col is None:
        raise ImportFileError("No date column found (expected a header such as 'Date').")
    if amount_col is None and debit_col is None:
        raise ImportFileError(
            "No amount column found (expected a header such as 'Amount', 'Debit' or 'Money Out')."
        )
    if len(rows) - 1 > MAX_ROWS:
        raise ImportFileError(f"The file has more than {MAX_ROWS} rows; split it into smaller files.")

    def cell(values: list[str], index: int | None) -> str:
        return values[index].strip() if index is not None and index < len(values) else ""

    # With one signed column, only negative amounts are spending - if there are any.
    signed = False
    if amount_col is not None and debit_col is None:
        signed = any(
            (amount := parse_amount(cell(values, amount_col))) is not None and amount < 0
            for values in rows[1:]
        )

    parsed: list[ParsedRow] = []
    skipped: list[SkippedRow] = []
    for line, values in enumerate(rows[1:], start=2):
        if not any(v.strip() for v in values):
            continue

        expense_date = parse_date(cell(values, date_col))
        if expense_date is None:
            skipped.append(SkippedRow(line, f"Unrecognised date '{cell(values, date_col)}'"))
            continue

        if debit_col is not None:
            raw_amount = cell(values, debit_col)
            if not raw_amount and cell(values, credit_col):
                skipped.append(SkippedRow(line, "Money in (income), not an expense"))
                continue
            amount = parse_amount(raw_amount)
            amount = abs(amount) if amount is not None else None
        else:
            amount = parse_amount(cell(values, amount_col))
            if amount is not None and signed:
                if amount >= 0:
                    skipped.append(SkippedRow(line, "Money in (income), not an expense"))
                    continue
                amount = -amount

        if amount is None:
            skipped.append(SkippedRow(line, "Missing or unreadable amount"))
            continue
        if amount <= 0:
            skipped.append(SkippedRow(line, "Amount must be more than 0"))
            continue
        if amount >= Decimal("100000000"):
            skipped.append(SkippedRow(line, "Amount is too large"))
            continue

        parsed.append(
            ParsedRow(
                row=line,
                expense_date=expense_date,
                amount=amount.quantize(Decimal("0.01")),
                note=cell(values, note_col)[:500] or None,
                category=cell(values, category_col)[:50] or None,
            )
        )
    return parsed, skipped


# ---------- Shared ----------

MAX_AMOUNT = Decimal("100000000")


def _expense_row(
    line: int,
    expense_date: date,
    amount: Decimal,
    note: str | None,
    category: str | None,
    skipped: list[SkippedRow],
) -> ParsedRow | None:
    """Validate a spending amount (positive) and build the row, or record why not."""
    if amount <= 0:
        skipped.append(SkippedRow(line, "Amount must be more than 0"))
        return None
    if amount >= MAX_AMOUNT:
        skipped.append(SkippedRow(line, "Amount is too large"))
        return None
    note = re.sub(r"\s+", " ", note or "").strip()[:500] or None
    return ParsedRow(line, expense_date, amount.quantize(Decimal("0.01")), note, category)


def _check_row_limit(rows: list) -> None:
    if len(rows) > MAX_ROWS:
        raise ImportFileError(f"The file has more than {MAX_ROWS} transactions; split it into smaller files.")


# ---------- QIF (Quicken, Microsoft Money) ----------

_QIF_DATE = re.compile(r"^\s*(\d{1,2})[/.-](\d{1,2})(?:[/.-]|'\s*)(\d{2,4})\s*$")


def _qif_date(text: str, day_first: bool) -> date | None:
    match = _QIF_DATE.match(text)
    if not match:
        return parse_date(text)
    a, b, year = int(match[1]), int(match[2]), int(match[3])
    if year < 100:
        year += 2000
    day, month = (a, b) if day_first else (b, a)
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_qif(raw: bytes) -> tuple[list[ParsedRow], list[SkippedRow]]:
    """Read a QIF file: records of one-letter fields, each record ending with '^'.

    D date, T/U amount (negative = spending), P payee, M memo, L category
    ("Food:Groceries" -> "Food"; "[Savings]" is a transfer between accounts).
    """
    text = decode(raw)
    records: list[tuple[int, dict[str, str]]] = []
    current: dict[str, str] = {}
    start = 1
    for number, line in enumerate(text.splitlines(), start=1):
        line = line.rstrip()
        if not line or line.startswith("!"):
            continue
        if line.startswith("^"):
            if current:
                records.append((start, current))
            current, start = {}, number + 1
            continue
        code, value = line[0], line[1:].strip()
        if code in "DTUPML" and code not in current:
            current[code] = value
    if current:
        records.append((start, current))

    if not records:
        raise ImportFileError("No transactions found in this QIF file.")
    _check_row_limit(records)

    # QIF dates have no fixed order: US Quicken writes month/day, UK Money day/month.
    # If any date only makes sense one way round, use that; otherwise assume day first.
    day_first = True
    for _, record in records:
        match = _QIF_DATE.match(record.get("D", ""))
        if match and int(match[2]) > 12:
            day_first = False
            break
        if match and int(match[1]) > 12:
            break

    parsed, skipped = [], []
    for line, record in records:
        expense_date = _qif_date(record.get("D", ""), day_first)
        if expense_date is None:
            skipped.append(SkippedRow(line, f"Unrecognised date '{record.get('D', '')}'"))
            continue
        amount = parse_amount(record.get("T") or record.get("U") or "")
        if amount is None:
            skipped.append(SkippedRow(line, "Missing or unreadable amount"))
            continue
        category = record.get("L") or None
        if category and category.startswith("["):
            skipped.append(SkippedRow(line, "Transfer between accounts, not an expense"))
            continue
        if amount >= 0:
            skipped.append(SkippedRow(line, "Money in (income), not an expense"))
            continue
        if category:
            category = category.split(":")[0].split("/")[0].strip()[:50] or None
        note = " - ".join(v for v in (record.get("P"), record.get("M")) if v)
        row = _expense_row(line, expense_date, -amount, note, category, skipped)
        if row:
            parsed.append(row)
    return parsed, skipped


# ---------- OFX / QFX ----------

_OFX_TRANSACTION = re.compile(r"<STMTTRN>(.*?)(?:</STMTTRN>|(?=<STMTTRN>)|</BANKTRANLIST>)", re.S | re.I)


def _ofx_field(block: str, name: str) -> str:
    match = re.search(rf"<{name}>([^<\r\n]*)", block, re.I)
    return match[1].strip() if match else ""


def parse_ofx(raw: bytes) -> tuple[list[ParsedRow], list[SkippedRow]]:
    """Read OFX/QFX (both the older SGML form and the XML form)."""
    text = decode(raw)
    blocks = _OFX_TRANSACTION.findall(text)
    if not blocks:
        raise ImportFileError("No transactions found in this OFX file.")
    _check_row_limit(blocks)

    parsed, skipped = [], []
    for index, block in enumerate(blocks, start=1):
        posted = _ofx_field(block, "DTPOSTED")
        try:
            expense_date = datetime.strptime(posted[:8], "%Y%m%d").date()
        except ValueError:
            skipped.append(SkippedRow(index, f"Unrecognised date '{posted}'"))
            continue
        amount = parse_amount(_ofx_field(block, "TRNAMT"))
        if amount is None:
            skipped.append(SkippedRow(index, "Missing or unreadable amount"))
            continue
        if amount >= 0:
            skipped.append(SkippedRow(index, "Money in (income), not an expense"))
            continue
        name, memo = _ofx_field(block, "NAME"), _ofx_field(block, "MEMO")
        note = name if not memo or memo == name else f"{name} - {memo}"
        row = _expense_row(index, expense_date, -amount, note, None, skipped)
        if row:
            parsed.append(row)
    return parsed, skipped


# ---------- PDF bank statements ----------

_MONEY = re.compile(r"(?<![\w.])-?£?\(?\d{1,3}(?:,\d{3})*\.\d{2}\)?(?:\s?(?:CR|DR))?(?![\w.])", re.I)
_PDF_DATE = re.compile(
    r"^\s*(\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}(?:\s+\d{2,4})?)\b"
)
_OUT_HEADERS = ("money out", "paid out", "debit", "debits", "withdrawals", "payments", "out")
_IN_HEADERS = ("money in", "paid in", "credit", "credits", "deposits", "receipts", "in")
_SKIP_LINE = re.compile(r"balance (brought|carried) forward|opening balance|closing balance|^\s*total", re.I)
_OPENING = re.compile(r"balance brought forward|opening balance|previous balance", re.I)


def _pdf_text(raw: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted:
            raise ImportFileError("This PDF is password-protected. Save an unprotected copy and try again.")
        pages = [page.extract_text(extraction_mode="layout") or "" for page in reader.pages]
    except (PdfReadError, ValueError, KeyError) as err:
        raise ImportFileError("This PDF could not be read.") from err
    return "\n".join(pages)


def _statement_year(text: str) -> int:
    years = [int(y) for y in re.findall(r"\b(20\d{2})\b", text)]
    return max(set(years), key=years.count) if years else date.today().year


def _pdf_date(text: str, year: int) -> date | None:
    text = text.strip()
    found = parse_date(text)
    if found:
        return found
    # "01 Dec" with no year: take the statement's year.
    return parse_date(f"{text} {year}")


def _column_positions(lines: list[str]) -> tuple[int | None, int | None, int | None]:
    """Find the header line and the character position where each amount column ends."""
    for line in lines:
        lower = line.lower()
        if "date" not in lower:
            continue
        def end_of(names):
            for name in names:
                match = re.search(rf"(?<![a-z]){re.escape(name)}(?![a-z])", lower)
                if match:
                    return match.end()
            return None
        out_end, in_end = end_of(_OUT_HEADERS), end_of(_IN_HEADERS)
        if out_end is not None and in_end is not None:
            balance = re.search(r"balance", lower)
            return out_end, in_end, balance.end() if balance else None
    return None, None, None


def parse_pdf(raw: bytes) -> tuple[list[ParsedRow], list[SkippedRow]]:
    """Read transactions from the text of a PDF bank statement.

    A transaction line starts with a date (lines without one inherit the previous
    date) and ends with one or more amounts. Spending is told apart from income by,
    in order of preference:

    1. which column the amount sits under ("Money out" / "Money in" headers),
    2. whether the running balance went down or up,
    3. a minus sign or "DR" (if no amount in the file has one, all are spending).
    """
    text = _pdf_text(raw)
    lines = text.splitlines()
    if not any(line.strip() for line in lines):
        raise ImportFileError(
            "No text found in this PDF. Scanned statements are images; download the statement "
            "from online banking instead, or export it as CSV."
        )

    year = _statement_year(text)
    out_end, in_end, _ = _column_positions(lines)
    has_signs = any(
        m.group().strip().startswith(("-", "(")) or m.group().strip().upper().endswith("DR")
        for line in lines
        for m in _MONEY.finditer(line)
    )

    candidates = []
    current_date: date | None = None
    previous_balance: Decimal | None = None
    for number, line in enumerate(lines, start=1):
        amounts = list(_MONEY.finditer(line))
        if _OPENING.search(line) and amounts:
            previous_balance = parse_amount(amounts[-1].group())
            continue
        date_match = _PDF_DATE.match(line)
        if date_match:
            parsed_date = _pdf_date(date_match[1], year)
            if parsed_date:
                current_date = parsed_date
        if not amounts or current_date is None or _SKIP_LINE.search(line):
            continue

        start = date_match.end() if date_match and parsed_date else 0
        description = line[start : amounts[0].start()].strip()
        if not description or re.fullmatch(r"[\d\s/.,-]*", description):
            continue
        candidates.append((number, current_date, description, amounts, line))

    if not candidates:
        raise ImportFileError(
            "No transactions found in this PDF. Each transaction line needs a date, a description "
            "and an amount; if this statement is laid out differently, export it as CSV instead."
        )
    _check_row_limit(candidates)

    parsed, skipped = [], []
    for number, expense_date, description, amounts, line in candidates:
        values = [parse_amount(m.group()) for m in amounts]
        amount = abs(values[0])
        balance = values[-1] if len(values) >= 2 else None

        if out_end is not None and in_end is not None:
            # The amount belongs to whichever header its right edge is nearest to.
            right = amounts[0].end()
            is_spending = abs(right - out_end) <= abs(right - in_end)
        elif balance is not None and previous_balance is not None:
            is_spending = balance < previous_balance
        elif has_signs:
            is_spending = values[0] < 0
        else:
            is_spending = True

        if balance is not None:
            previous_balance = balance
        if not is_spending:
            skipped.append(SkippedRow(number, "Money in (income), not an expense"))
            continue
        row = _expense_row(number, expense_date, amount, description, None, skipped)
        if row:
            parsed.append(row)
    return parsed, skipped


# ---------- Choosing the reader ----------

SUPPORTED = "CSV, PDF, QIF (Quicken / Microsoft Money; .mif files too) or OFX/QFX"


def parse_file(raw: bytes, filename: str | None) -> tuple[list[ParsedRow], list[SkippedRow]]:
    name = (filename or "").lower()
    head = raw[:2048].lstrip(b"\xef\xbb\xbf \t\r\n").upper()

    if head.startswith(b"%PDF") or name.endswith(".pdf"):
        if not head.startswith(b"%PDF"):
            raise ImportFileError("This file is named .pdf but isn't a PDF.")
        return parse_pdf(raw)
    if head.startswith(b"!TYPE") or head.startswith(b"!ACCOUNT") or name.endswith((".qif", ".mif")):
        return parse_qif(raw)
    if b"OFXHEADER" in head or b"<OFX>" in head or name.endswith((".ofx", ".qfx")):
        return parse_ofx(raw)
    if name.endswith((".csv", ".txt")) or not name or "." not in name:
        return parse_csv(raw)
    raise ImportFileError(f"Unsupported file type. Upload {SUPPORTED}.")
