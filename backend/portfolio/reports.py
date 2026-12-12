from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.views import APIView

from . import analytics
from .api import book_for

NOTE = ("Based on records you entered and available market data. Past amounts are converted at the latest "
        "exchange rate, so returns exclude currency movements. For information only; not financial advice.")


class Pct(float):
    """A fraction shown as a percentage."""


def pct(x):
    return None if x is None else Pct(x)


def portfolio_sections(book, heading):
    s, h = analytics.summary(book), analytics.history(book, 12)
    cur = s["currency"]
    overview = [
        ["Current value", s["value"]], ["Total contributed", s["contributed"]], ["Total withdrawn", s["withdrawn"]],
        ["Unrealised gain", s["unrealised"]], ["Realised gain", s["realised"]],
        ["Dividends and interest", s["income"]], ["Fees", s["fees"]], ["Total gain", s["total_gain"]],
        ["Return on contributions", pct(s["return_pct"])], ["Annualised return", pct(s["annualised_pct"])],
    ]
    names = ", ".join(f"{u['name']} ({u['currency']})" for u in s["unconverted"])
    return heading, s["as_of"], NOTE + (f" Left out for lack of an exchange rate: {names}." if names else ""), [
        ("Summary", ["Measure", f"Amount ({cur})"], overview),
        ("Holdings",
         ["Investment", "Portfolio", "Type", "Institution", "Currency", "Value", f"Value ({cur})", "Gain", "Return",
          "Valued on"],
         [[p["name"], p["portfolio_name"], p["asset_label"], p["institution"], p["currency"], p["value"],
           p["value_base"], p["total_gain"], pct(p["return_pct"]), p["valued_on"]] for p in s["positions"]]),
        ("Allocation", ["Asset type", f"Value ({cur})", "Share"],
         [[a["label"], a["value"], pct(a["share"])] for a in s["allocation"]["asset_class"]]),
        ("Monthly performance", ["Period ending", f"Value ({cur})", f"Net invested ({cur})", "Return"],
         [[p["date"], p["value"], p["net_invested"], pct(p["return_pct"])] for p in h["points"]]),
    ]


def statement_sections(book):
    inv = book.investments[0]
    p = book.position(inv)
    rows = [
        [t.date, t.get_type_display() + (" (reinvested)" if t.reinvested else ""), t.quantity, t.amount, t.notes]
        for t in book.records[inv.id].transactions
    ]
    return f"Statement: {inv.name}", book.today, NOTE, [
        ("Summary", ["Measure", f"Amount ({inv.currency})"], [
            ["Current value", p["value"]], ["Contributed", p["contributed"]], ["Withdrawn", p["withdrawn"]],
            ["Dividends and interest", p["income"]], ["Fees", p["fees"]], ["Realised gain", p["realised"]],
            ["Unrealised gain", p["unrealised"]], ["Total gain", p["total_gain"]],
            ["Return on contributions", pct(p["return_pct"])],
        ]),
        ("Transactions", ["Date", "Type", "Units", f"Amount ({inv.currency})", "Notes"], rows),
        ("Recorded values", ["Date", "Value"], [[d, v] for d, v in book.records[inv.id].valuations]),
    ]


def excel(title, as_of, note, sections):
    wb = Workbook()
    wb.remove(wb.active)
    for name, header, rows in sections:
        ws = wb.create_sheet(name)
        ws.append([title])
        ws.append([f"As of {as_of}"])
        ws.append([])
        ws.append(header)
        for row in rows:
            ws.append([float(c) if isinstance(c, Pct) else c for c in row])
            for cell, raw in zip(ws[ws.max_row], row):
                if isinstance(raw, str):
                    cell.data_type = "s"  # text typed by the user must never run as a formula
                elif isinstance(raw, Pct):
                    cell.number_format = "0.0%"
                elif hasattr(raw, "year"):
                    cell.number_format = "yyyy-mm-dd"
                elif raw is not None:
                    cell.number_format = "#,##0.00######" if header[cell.column - 1] == "Units" else "#,##0.00"
        ws["A1"].data_type = "s"
        ws["A1"].font = Font(bold=True, size=14)
        for cell in ws[4]:
            cell.font = Font(bold=True)
        ws.freeze_panes = "A5"
        for i, h in enumerate(header):
            longest = max([len(h), *(len(str(r[i])) for r in rows if isinstance(r[i], str))])
            ws.column_dimensions[get_column_letter(i + 1)].width = min(max(longest, 14) + 2, 45)
    wb.worksheets[0].append([])
    wb.worksheets[0].append([note])
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def pdf(title, as_of, note, sections):
    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small", fontSize=8, leading=10)
    number = small.clone("number", alignment=2)

    def cell(c):
        if c is None or c == "":
            return Paragraph("-", small)
        if isinstance(c, Pct):
            return Paragraph(f"{c * 100:.1f}%", number)
        if isinstance(c, str) or hasattr(c, "year"):
            return Paragraph(escape(str(c)), small)
        return Paragraph(f"{c:,.2f}", number)

    story = [Paragraph(escape(title), styles["Title"]), Paragraph(f"As of {as_of}", styles["Normal"]), Spacer(1, 12)]
    for name, header, rows in sections:
        story.append(Paragraph(name, styles["Heading2"]))
        if not rows:
            story.append(Paragraph("Nothing recorded.", small))
            continue
        numeric = [any(isinstance(r[i], (float, Decimal)) for r in rows) for i in range(len(header))]
        body = [[Paragraph(f"<b>{escape(h)}</b>", number if n else small) for h, n in zip(header, numeric)]] + [[cell(c) for c in r] for r in rows]
        table = Table(body, repeatRows=1, hAlign="LEFT", colWidths=[740 / len(header)] * len(header)
                      if len(header) > 4 else [170] * len(header))
        table.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor("#444444")),
            ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#dddddd")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story += [table, Spacer(1, 12)]
    story.append(Paragraph(escape(note), small))
    out = BytesIO()
    SimpleDocTemplate(out, pagesize=landscape(A4), title=title, margin=40, leftMargin=45, rightMargin=45).build(story)
    return out.getvalue()


def download(request, name, content):
    kind = request.query_params.get("type", "pdf")
    if kind not in ("pdf", "xlsx"):
        raise ValidationError({"type": "Use pdf or xlsx."})
    mime = "application/pdf" if kind == "pdf" else \
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    response = HttpResponse((pdf if kind == "pdf" else excel)(*content), content_type=mime)
    response["Content-Disposition"] = f'attachment; filename="{name}.{kind}"'
    return response


class PortfolioReport(APIView):
    def get(self, request):
        book = book_for(request)
        pid = request.query_params.get("portfolio")
        title = request.user.portfolios.get(pk=pid).name if pid else "All investments"
        return download(request, f"portfolio-report-{book.today}", portfolio_sections(book, title))


class StatementReport(APIView):
    def get(self, request, pk):
        book = analytics.Book(request.user, investment_id=pk)
        if not book.investments:
            raise NotFound("Investment not found.")
        return download(request, f"statement-{pk}-{book.today}", statement_sections(book))
