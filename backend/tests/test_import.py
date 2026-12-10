import json
from datetime import date
from decimal import Decimal

import pytest

from app.importer import parse_amount, parse_date


def upload(client, text, dry_run=False, name="statement.csv"):
    return client.post(
        "/expenses/import",
        params={"dry_run": dry_run},
        files={"file": (name, text.encode(), "text/csv")},
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-12-01", date(2026, 12, 1)),
        ("01/12/2026", date(2026, 12, 1)),
        ("1 Dec 2026", date(2026, 12, 1)),
        ("2026-12-01 14:03:22", date(2026, 12, 1)),
        ("nonsense", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12.50", Decimal("12.50")),
        ("-£1,234.56", Decimal("-1234.56")),
        ("(4.20)", Decimal("-4.20")),
        ("abc", None),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == expected


def test_import_signed_amounts_skips_income(client):
    csv_text = (
        "Date,Description,Amount\n"
        "01/12/2026,TESCO STORES,-23.40\n"
        "02/12/2026,SALARY,2000.00\n"
        "03/12/2026,UBER TRIP,-12.00\n"
    )

    result = upload(client, csv_text).json()

    assert result["imported"] == 2
    assert [(r["category"], r["category_source"]) for r in result["rows"]] == [
        ("Groceries", "merchant"),
        ("Transport", "merchant"),
    ]
    assert result["skipped"] == [{"row": 3, "reason": "Money in (income), not an expense"}]
    assert len(client.get("/expenses").json()) == 2


def test_import_debit_credit_columns_and_category_column(client):
    csv_text = (
        "Transaction Date;Payee;Money Out;Money In;Category\n"
        "2026-12-01;Landlord;650.00;;rent\n"
        "2026-12-02;Refund;;10.00;\n"
        "2026-12-03;Mystery shop;5.00;;\n"
    )

    result = upload(client, csv_text).json()

    assert [(r["category"], r["category_source"]) for r in result["rows"]] == [
        ("Rent", "file"),
        ("Uncategorised", "default"),
    ]
    assert result["skipped"][0]["row"] == 3


def test_import_dry_run_saves_nothing(client):
    result = upload(client, "Date,Amount,Memo\n2026-12-01,9.99,Netflix\n", dry_run=True).json()

    assert result["dry_run"] is True
    assert result["imported"] == 0
    assert len(result["rows"]) == 1
    assert client.get("/expenses").json() == []


def test_import_skips_duplicates(client):
    csv_text = "Date,Amount,Memo\n2026-12-01,9.99,Netflix\n2026-12-01,9.99,Netflix\n"
    upload(client, csv_text)

    second = upload(client, csv_text + "2026-12-02,3.00,Costa\n").json()

    assert second["imported"] == 1
    assert [s["reason"] for s in second["skipped"]] == ["Already imported"] * 2
    assert len(client.get("/expenses").json()) == 3


def test_import_reports_bad_rows(client):
    csv_text = "Date,Amount,Memo\nyesterday,5,Coffee\n2026-12-01,,Coffee\n2026-12-01,0,Coffee\n"

    result = upload(client, csv_text).json()

    assert result["imported"] == 0
    assert [s["row"] for s in result["skipped"]] == [2, 3, 4]


@pytest.mark.parametrize(
    "csv_text",
    ["", "Description,Amount\nTesco,5\n", "Date,Description\n2026-12-01,Tesco\n"],
)
def test_import_rejects_unusable_files(client, csv_text):
    assert upload(client, csv_text).status_code == 422


def test_import_needs_login(anon_client):
    assert upload(anon_client, "Date,Amount\n2026-12-01,5\n").status_code == 401


# ---------- Other file types ----------

from tests.pdfgen import make_pdf  # noqa: E402


def upload_bytes(client, raw, name, dry_run=False):
    return client.post(
        "/expenses/import",
        params={"dry_run": dry_run},
        files={"file": (name, raw, "application/octet-stream")},
    )


QIF = b"""!Type:Bank
D01/12/2026
T2,450.00
PACME LTD
LSalary
^
D02/12/2026
T-34.12
PTESCO STORES
LFood:Groceries
^
D03/12/2026
T-8.10
PTFL TRAVEL CHARGE
^
D04/12/2026
T-200.00
PTransfer to savings
L[Savings]
^
"""


def test_import_qif(client):
    result = upload_bytes(client, QIF, "money-export.qif").json()

    assert [(r["note"], r["category"], r["category_source"]) for r in result["rows"]] == [
        ("TESCO STORES", "Food", "file"),
        ("TFL TRAVEL CHARGE", "Transport", "merchant"),
    ]
    assert result["rows"][0]["expense_date"] == "2026-12-02"
    assert [s["reason"] for s in result["skipped"]] == [
        "Money in (income), not an expense",
        "Transfer between accounts, not an expense",
    ]


def test_import_mif_is_read_as_qif(client):
    result = upload_bytes(client, QIF, "export.mif").json()

    assert result["imported"] == 2


def test_qif_month_first_dates(client):
    raw = b"!Type:Bank\nD12/25/2026\nT-10.00\nPGift shop\n^\nD12/01'26\nT-5.00\nPCafe\n^\n"

    result = upload_bytes(client, raw, "quicken.qif").json()

    assert [r["expense_date"] for r in result["rows"]] == ["2026-12-25", "2026-12-01"]


def test_import_ofx(client):
    raw = b"""OFXHEADER:100
DATA:OFXSGML
<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>
<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261202120000<TRNAMT>-34.12<NAME>TESCO STORES<MEMO>Card payment
<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20261201<TRNAMT>2450.00<NAME>ACME LTD
</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>
"""
    result = upload_bytes(client, raw, "statement.ofx").json()

    assert [(r["expense_date"], r["note"], r["amount"]) for r in result["rows"]] == [
        ("2026-12-02", "TESCO STORES - Card payment", "34.12")
    ]
    assert len(result["skipped"]) == 1


STATEMENT_WITH_COLUMNS = [
    "Northbank plc                     Current account statement",
    "Statement period: 1 December 2026 to 31 December 2026",
    "Date        Description                  Paid out     Paid in     Balance",
    "            Balance brought forward                                2,000.00",
    "01 Dec      SALARY ACME LTD                             2,450.00   4,450.00",
    "01 Dec      LANDLORD RENT DEC              650.00                  3,800.00",
    "02 Dec      TESCO STORES 2041               34.12                  3,765.88",
    "            COSTA COFFEE                     3.45                  3,762.43",
    "06 Dec      REFUND ASOS                                   15.00    3,777.43",
    "            Balance carried forward                                3,777.43",
]


def test_import_pdf_with_money_in_and_out_columns(client):
    result = upload_bytes(client, make_pdf(STATEMENT_WITH_COLUMNS), "statement.pdf").json()

    assert [(r["expense_date"], r["note"], r["amount"]) for r in result["rows"]] == [
        ("2026-12-01", "LANDLORD RENT DEC", "650.00"),
        ("2026-12-02", "TESCO STORES 2041", "34.12"),
        ("2026-12-02", "COSTA COFFEE", "3.45"),
    ]
    assert [s["reason"] for s in result["skipped"]] == ["Money in (income), not an expense"] * 2


def test_import_pdf_uses_balance_when_there_is_one_amount_column(client):
    lines = [
        "Date         Details                          Amount      Balance",
        "Opening balance                                            500.00",
        "03/12/2026   NETFLIX.COM                       10.99       489.01",
        "04/12/2026   PAYPAL TRANSFER IN                40.00       529.01",
        "05/12/2026   AMAZON.CO.UK                      24.99       504.02",
    ]

    result = upload_bytes(client, make_pdf(lines), "statement.pdf").json()

    assert [r["note"] for r in result["rows"]] == ["NETFLIX.COM", "AMAZON.CO.UK"]


def test_import_pdf_with_signed_amounts(client):
    lines = [
        "2026-12-03  Uber trip            -12.40",
        "2026-12-04  Interest              1.20",
        "2026-12-05  Sainsburys Local     -8.75",
    ]

    result = upload_bytes(client, make_pdf(lines), "statement.pdf").json()

    assert [r["amount"] for r in result["rows"]] == ["12.40", "8.75"]


def test_pdf_without_text_is_rejected(client):
    response = upload_bytes(client, make_pdf([]), "scan.pdf")

    assert response.status_code == 422
    assert "Scanned" in response.json()["detail"]


def test_fake_pdf_is_rejected(client):
    response = upload_bytes(client, b"Date,Amount\n2026-12-01,5\n", "statement.pdf")

    assert response.status_code == 422


def test_unsupported_file_type(client):
    response = upload_bytes(client, b"\x89PNG\r\n", "photo.png")

    assert response.status_code == 422
    assert "Unsupported file type" in response.json()["detail"]


def test_import_returns_a_category_summary(client):
    csv_text = (
        "Date,Description,Amount,Category\n"
        "01/12/2026,Tesco,-20.00,Food\n"
        "02/12/2026,Odeon,-12.00,Entertainment\n"
        "03/12/2026,Sainsbury's,-5.50,Food\n"
    )

    result = upload(client, csv_text, dry_run=True).json()

    assert result["total"] == "37.50"
    assert result["summary"] == [
        {"category": "Food", "count": 2, "total": "25.50"},
        {"category": "Entertainment", "count": 1, "total": "12.00"},
    ]


def test_import_summary_is_in_the_base_currency(client):
    csv_text = "Date,Description,Amount (EUR)\n01/12/2026,Cafe,-10.00\n"

    result = upload(client, csv_text).json()

    assert result["total"] == "8.50"
    assert result["summary"][0]["total"] == "8.50"


def test_categories_chosen_in_the_preview_win(client):
    csv_text = (
        "Date,Description,Amount,Category\n"
        "01/12/2026,TESCO STORES,-23.40,\n"
        "02/12/2026,LANDLORD,-650.00,Rent\n"
        "03/12/2026,UBER TRIP,-12.00,\n"
    )
    response = client.post(
        "/expenses/import",
        files={"file": ("statement.csv", csv_text, "text/csv")},
        data={"categories": json.dumps({"2": "groceries", "4": "Transport"})},
    )

    rows = response.json()["rows"]
    assert [(r["category"], r["category_source"]) for r in rows] == [
        ("Groceries", "chosen"), ("Rent", "file"), ("Transport", "chosen"),
    ]
    categories = {e["note"]: e["category"]["name"] for e in client.get("/expenses").json()}
    assert categories == {"TESCO STORES": "Groceries", "LANDLORD": "Rent", "UBER TRIP": "Transport"}


@pytest.mark.parametrize("bad", ["not json", '["Food"]', '{"x": "Food"}', '{"2": "' + "A" * 51 + '"}'])
def test_bad_chosen_categories_are_rejected(client, bad):
    response = client.post(
        "/expenses/import",
        files={"file": ("statement.csv", "Date,Description,Amount\n01/12/2026,X,-1\n", "text/csv")},
        data={"categories": bad},
    )

    assert response.status_code == 422


# ---------- Categories from merchant names ----------


def test_merchant_rules_categorise_rows_without_a_category(client):
    csv_text = (
        "Date,Description,Amount\n"
        "01/12/2026,TESCO STORES 2041,-34.12\n"
        "02/12/2026,UBER EATS ORDER,-18.00\n"
        "03/12/2026,PUREGYM LIVERPOOL,-24.99\n"
        "04/12/2026,NETFLIX.COM,-10.99\n"
        "05/12/2026,MYSTERY SHOP,-5.00\n"
    )

    rows = upload(client, csv_text, dry_run=True).json()["rows"]

    assert [(r["category"], r["category_source"]) for r in rows] == [
        ("Groceries", "merchant"),
        ("Food", "merchant"),
        ("Gym", "merchant"),
        ("Subscriptions", "merchant"),
        ("Uncategorised", "default"),
    ]


def test_the_users_own_choice_for_a_merchant_is_remembered(client, make_expense):
    make_expense(note="TESCO STORES 2041", category="Food", expense_date="2026-11-01")

    rows = upload(
        client, "Date,Description,Amount\n02/12/2026,TESCO STORES 0099,-12.00\n", dry_run=True
    ).json()["rows"]

    assert (rows[0]["category"], rows[0]["category_source"]) == ("Food", "history")


def test_file_category_column_beats_merchant_rules(client):
    rows = upload(
        client, "Date,Description,Amount,Category\n02/12/2026,TESCO,-12.00,Household\n", dry_run=True
    ).json()["rows"]

    assert (rows[0]["category"], rows[0]["category_source"]) == ("Household", "file")


# ---------- Excel ----------


def _xlsx(rows) -> bytes:
    import io

    from openpyxl import Workbook

    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_import_excel_with_title_rows(client):
    from datetime import datetime

    raw = _xlsx([
        ["Monzo statement"],
        ["Account 12345678"],
        [],
        ["Date", "Description", "Money Out", "Money In", "Category"],
        [datetime(2026, 12, 1), "TESCO STORES", 34.12, None, None],
        [datetime(2026, 12, 2), "SALARY", None, 2450.00, None],
        [datetime(2026, 12, 3), "LANDLORD", 650, None, "Rent"],
    ])

    response = client.post(
        "/expenses/import",
        params={"dry_run": True},
        files={"file": ("statement.xlsx", raw, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )

    result = response.json()
    assert response.status_code == 200, result
    assert [(r["expense_date"], r["amount"], r["note"], r["category"]) for r in result["rows"]] == [
        ("2026-12-01", "34.12", "TESCO STORES", "Groceries"),
        ("2026-12-03", "650.00", "LANDLORD", "Rent"),
    ]
    assert result["skipped"] == [{"row": 6, "reason": "Money in (income), not an expense"}]


def test_old_xls_files_get_a_clear_message(client):
    response = client.post(
        "/expenses/import",
        files={"file": ("statement.xls", b"\xd0\xcf\x11\xe0", "application/vnd.ms-excel")},
    )

    assert response.status_code == 422
    assert ".xlsx" in response.json()["detail"]


def test_pdf_statement_year_ignores_numbers_that_look_like_years():
    from app.importer import _statement_year

    text = "Statement period: 1 to 7 December 2026\n02 Dec  TESCO STORES 2041  34.12\n"
    assert _statement_year(text) == 2026


def test_pdf_statement_year_prefers_numeric_dates_over_store_numbers():
    from app.importer import _statement_year

    text = "Printed 01/12/2026\n02 Dec TESCO STORES 2041 34.12\n03 Dec TESCO STORES 2041 5.00\n"
    assert _statement_year(text) == 2026


def test_pdf_statement_year_never_uses_a_future_store_number():
    from datetime import date

    from app.importer import _statement_year

    assert _statement_year("02 Dec TESCO STORES 2041 34.12\n") == date.today().year
