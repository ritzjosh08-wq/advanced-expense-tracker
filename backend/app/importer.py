"""Turn bank and finance-software exports into expense rows.

Supported files (``parse_file`` picks the reader from the content and file name):

* CSV  - bank statement exports (this section)
* XLSX - Excel workbooks (first sheet, read like a CSV)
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
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.currencies import is_supported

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
CURRENCY_COLUMNS = {"currency", "ccy", "currency code", "transaction currency"}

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
    currency: str | None = None  # ISO code from a currency column; None: the file's currency


@dataclass
class SkippedRow:
    row: int
    reason: str


def _normalise(header: str) -> str:
    return re.sub(r"\s+", " ", header.strip().lower().replace("_", " "))


def _find(headers: list[str], names: set[str]) -> int | None:
    for index, header in enumerate(headers):
        # "Amount (USD)" is the amount column; the code itself is read by detect_currency.
        name = _normalise(header)
        if name in names or re.sub(r"\s*\([a-z]{3}\)$", "", name) in names:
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


_CURRENCY_SIGNS = "£$€¥₹₩₺₽₦₱฿₫₪"
# A currency code before or after the number: "USD 12.50", "12.50 EUR".
_CODE_AROUND_NUMBER = re.compile(r"^[A-Za-z]{3}(?=[\s\d(-])|(?<=[\d\s)])[A-Za-z]{3}$")


def parse_amount(text: str) -> Decimal | None:
    text = text.strip()
    if not text:
        return None
    text = _CODE_AROUND_NUMBER.sub(
        lambda m: "" if is_supported(m.group().upper()) else m.group(), text
    ).strip()
    negative = text.startswith("(") and text.endswith(")")
    text = re.sub(r"\b(?:US|CA|C|A|NZ|HK|S|MX|R)\$", "$", text)  # "US$12" -> "$12"
    cleaned = re.sub(rf"[{_CURRENCY_SIGNS}\s()]", "", text)
    if re.search(r",\d{1,2}(?:CR|DR)?$", cleaned, re.I):
        cleaned = cleaned.replace(".", "").replace(",", ".")  # "1.234,56": decimal comma
    cleaned = cleaned.replace(",", "")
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
    return parse_table(rows)


def _header_index(rows: list[list[str]]) -> int:
    """The header row: the first of the top 20 rows naming a date and an amount column.

    Bank exports (Excel ones especially) often start with a title, account number or
    blank lines before the real column headings.
    """
    for index, values in enumerate(rows[:20]):
        if _find(values, DATE_COLUMNS) is not None and (
            _find(values, AMOUNT_COLUMNS) is not None or _find(values, DEBIT_COLUMNS) is not None
        ):
            return index
    return 0


def parse_table(rows: list[list[str]]) -> tuple[list[ParsedRow], list[SkippedRow]]:
    """Rows of cells (from a CSV or a spreadsheet) with a header row somewhere at the top."""
    start = _header_index(rows)
    first_line = start + 1  # 1-based line number of the header in the file
    rows = rows[start:]

    headers = rows[0] if rows else []
    date_col = _find(headers, DATE_COLUMNS)
    amount_col = _find(headers, AMOUNT_COLUMNS)
    debit_col = _find(headers, DEBIT_COLUMNS)
    credit_col = _find(headers, CREDIT_COLUMNS)
    note_col = _find(headers, NOTE_COLUMNS)
    category_col = _find(headers, CATEGORY_COLUMNS)
    currency_col = _find(headers, CURRENCY_COLUMNS)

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
    for line, values in enumerate(rows[1:], start=first_line + 1):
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

        row_currency = cell(values, currency_col).upper()
        parsed.append(
            ParsedRow(
                row=line,
                expense_date=expense_date,
                amount=amount,  # rounded to its currency's decimals later
                note=cell(values, note_col)[:500] or None,
                category=cell(values, category_col)[:50] or None,
                currency=row_currency if is_supported(row_currency) else None,
            )
        )
    return parsed, skipped


# ---------- Excel (.xlsx) ----------


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        return format(Decimal(repr(value)), "f")
    return str(value).strip()


def parse_xlsx(raw: bytes) -> tuple[list[ParsedRow], list[SkippedRow]]:
    """The first sheet of an Excel workbook, read like a CSV (header row found automatically)."""
    from openpyxl import load_workbook
    from zipfile import BadZipFile

    try:
        workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except (BadZipFile, KeyError, ValueError, OSError) as error:
        raise ImportFileError("This Excel file couldn't be read. Save it as .xlsx or CSV and try again.") from error
    try:
        sheet = workbook.worksheets[0]
        rows = [
            [_cell_text(value) for value in row]
            for row in sheet.iter_rows(values_only=True, max_row=MAX_ROWS + 25)
        ]
    finally:
        workbook.close()
    if not any(any(cell for cell in row) for row in rows):
        raise ImportFileError("The spreadsheet is empty.")
    return parse_table(rows)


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
    return ParsedRow(line, expense_date, amount, note, category)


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

_MONEY = re.compile(
    r"(?<![\w.])-?[£$€¥₹]?\(?\d{1,3}(?:,\d{3})*\.\d{2}\)?(?:\s?(?:CR|DR))?(?![\w.])", re.I
)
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


_MONTH_YEAR = re.compile(
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?,?\s+(20\d{2})\b", re.I
)
_NUMERIC_DATE_YEAR = re.compile(r"\b\d{1,2}[/.-]\d{1,2}[/.-](20\d{2})\b")


def _statement_year(text: str) -> int:
    """The year of a statement whose rows show only day and month ("01 Dec").

    Years written as part of a date ("December 2026", "01/12/2026") count first, so numbers
    that merely look like years (a store number such as "TESCO STORES 2041") are ignored.
    Failing that, any plausible year (not in the future), else the current year.
    """
    this_year = date.today().year
    for found in (_MONTH_YEAR.findall(text) + _NUMERIC_DATE_YEAR.findall(text), re.findall(r"\b(20\d{2})\b", text)):
        years = [int(y) for y in found if 2000 <= int(y) <= this_year + 1]
        if years:
            return max(set(years), key=years.count)
    return this_year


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


# ---------- Currency ----------

# Longest first, so "US$" is not counted as "$" too. ¥ is read as yen and $ as US dollars;
# the import preview lets the user pick another currency.
_SYMBOL_CURRENCIES = [
    ("US$", "USD"), ("CA$", "CAD"), ("NZ$", "NZD"), ("HK$", "HKD"), ("MX$", "MXN"),
    ("A$", "AUD"), ("C$", "CAD"), ("S$", "SGD"), ("R$", "BRL"),
    ("£", "GBP"), ("€", "EUR"), ("₹", "INR"), ("₩", "KRW"), ("₺", "TRY"), ("₽", "RUB"),
    ("₦", "NGN"), ("₱", "PHP"), ("฿", "THB"), ("₫", "VND"), ("₪", "ILS"), ("¥", "JPY"), ("$", "USD"),
]
# Explicit statements: OFX <CURDEF>GBP, "Currency: EUR", a header like "Amount (USD)".
_DECLARED = re.compile(
    r"<CURDEF>\s*([A-Z]{3})|currency\s*(?:code)?\s*[:=]\s*([A-Z]{3})\b|amount\s*\(([A-Z]{3})\)", re.I
)
# A code written next to a number: "EUR 12.50", "12.50 USD".
_CODE_BY_NUMBER = re.compile(r"\b([A-Z]{3})\s?-?\(?\d|\d\)?\s?([A-Z]{3})\b")


def _file_text(raw: bytes, filename: str | None) -> str:
    if raw[:4] == b"PK\x03\x04":  # Excel: read its cells as tab-separated text
        try:
            from openpyxl import load_workbook

            workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            try:
                return "\n".join(
                    "\t".join(_cell_text(v) for v in row)
                    for row in workbook.worksheets[0].iter_rows(values_only=True, max_row=500)
                )
            finally:
                workbook.close()
        except Exception:
            return ""
    if raw[:5] == b"%PDF-" or (filename or "").lower().endswith(".pdf"):
        try:
            return _pdf_text(raw)
        except ImportFileError:
            return ""
    try:
        return decode(raw)
    except ImportFileError:
        return ""


def detect_currency(raw: bytes, filename: str | None = None) -> str | None:
    """The currency a statement is in, if the file says or shows it; None if unclear."""
    text = _file_text(raw, filename)
    for match in _DECLARED.finditer(text):
        code = next(group for group in match.groups() if group).upper()
        if is_supported(code):
            return code

    votes: Counter[str] = Counter()
    for match in _CODE_BY_NUMBER.finditer(text):
        code = match[1] or match[2]
        if is_supported(code):
            votes[code] += 1
    for symbol, code in _SYMBOL_CURRENCIES:
        votes[code] += text.count(symbol)
        text = text.replace(symbol, " ")
    if not votes or votes.most_common(1)[0][1] == 0:
        return None
    return votes.most_common(1)[0][0]


# ---------- Choosing the reader ----------

SUPPORTED = "CSV, Excel (.xlsx), PDF, QIF (Quicken / Microsoft Money; .mif files too) or OFX/QFX"


def parse_file(raw: bytes, filename: str | None) -> tuple[list[ParsedRow], list[SkippedRow]]:
    name = (filename or "").lower()
    head = raw[:2048].lstrip(b"\xef\xbb\xbf \t\r\n").upper()

    if name.endswith(".xls"):
        raise ImportFileError("Old .xls files aren't supported. In Excel, save it as .xlsx or CSV.")
    if raw[:4] == b"PK\x03\x04" or name.endswith((".xlsx", ".xlsm")):
        return parse_xlsx(raw)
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
