"""Informe mensual en PDF: resumen, gastos por categoría, presupuestos y mayores gastos."""

import datetime as dt
import io
from typing import Any
from xml.sax.saxutils import escape

from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlmodel import Session, col, select

from app.config import Settings
from app.models import Category, Expense
from app.periods import Month
from app.services import reports
from app.services.budgets import budget_status
from app.services.formatting import format_number, money
from app.services.money import base_amount

MONTHS = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]  # fmt: skip
LEVELS = {"ok": "En regla", "warning": "Cerca del límite", "over": "Superado"}
INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#6b7785")
LINE = colors.HexColor("#d9dee5")
ACCENT = colors.HexColor("#2f6fde")
GOOD = colors.HexColor("#1f8a4c")
BAD = colors.HexColor("#c0392b")
WARN = colors.HexColor("#b7791f")
TOP_EXPENSES = 5
PIE_COLUMN = 165


def month_title(month: Month) -> str:
    return f"{MONTHS[month.month - 1]} de {month.year}"


def _safe(text: str) -> str:
    """Texto apto para las fuentes estándar del PDF (Latin-1) y para el marcado de Paragraph."""
    return escape(text.encode("cp1252", "replace").decode("cp1252"))


def _delta(value: float | None) -> str:
    if value is None:
        return "sin dato previo"
    sign = "+" if value > 0 else "-" if value < 0 else ""
    return f"{sign}{format_number(abs(value), 1, 'es')} %"


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], textColor=INK, fontSize=20, alignment=0),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], textColor=INK, fontSize=13, spaceBefore=14
        ),
        "body": ParagraphStyle("b", parent=base["BodyText"], textColor=INK, fontSize=9.5),
        "muted": ParagraphStyle("m", parent=base["BodyText"], textColor=MUTED, fontSize=8.5),
        "cell": ParagraphStyle("c", parent=base["BodyText"], textColor=INK, fontSize=9, leading=11),
    }


def _table(rows: list[list[Any]], widths: list[float], numeric_from: int = 1) -> Table:
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
                ("TEXTCOLOR", (0, 1), (-1, -1), INK),
                ("ALIGN", (numeric_from, 0), (-1, -1), "RIGHT"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, LINE),
                ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINE),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return table


def _pie(items: list[dict[str, Any]]) -> Drawing | None:
    items = [i for i in items if i["current"] > 0]
    if not items:
        return None
    drawing = Drawing(160, 160)
    pie = Pie()
    pie.x, pie.y, pie.width, pie.height = 10, 10, 140, 140
    pie.data = [i["current"] for i in items]
    pie.labels = None
    pie.sideLabels = False
    pie.slices.strokeWidth = 0.5
    pie.slices.strokeColor = colors.white
    for index, item in enumerate(items):
        pie.slices[index].fillColor = colors.HexColor(item["color"])
    drawing.add(pie)
    return drawing


def _top_expenses(session: Session, month: Month, categories: dict[int, Category]) -> list[Any]:
    amount = base_amount(Expense)
    query = (
        select(Expense, amount)
        .where(Expense.date >= month.start, Expense.date < month.end)
        .order_by(amount.desc(), col(Expense.id))
        .limit(TOP_EXPENSES)
    )
    return [
        (expense, float(base), categories.get(expense.category_id))
        for expense, base in session.exec(query).all()
    ]


def build_monthly_pdf(session: Session, settings: Settings, month: Month) -> bytes:
    """Genera el informe del mes en la moneda principal y lo devuelve como bytes PDF."""
    report = reports.monthly_report(session, month)
    budgets = budget_status(session, month)
    categories = {c.id: c for c in session.exec(select(Category)) if c.id is not None}
    totals = report["totals"]
    previous = report["comparisons"]["previous"]
    styles = _styles()

    def fmt(value: float) -> str:
        return money(value, settings)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"Informe de {month_title(month)}",
        author="AppGastos",
    )
    width = doc.width
    story: list[Any] = [
        Paragraph("AppGastos", styles["muted"]),
        Paragraph(f"Informe de {month_title(month)}", styles["title"]),
    ]

    # Resumen
    savings = totals["savings_rate"]
    summary = [
        ["", "Este mes", "Mes anterior", "Variación"],
        [
            "Ingresos",
            fmt(totals["income"]),
            fmt(previous["totals"]["income"]),
            _delta(previous["delta_pct"]["income"]),
        ],
        [
            "Gastos",
            fmt(totals["expense"]),
            fmt(previous["totals"]["expense"]),
            _delta(previous["delta_pct"]["expense"]),
        ],
        [
            "Balance",
            fmt(totals["balance"]),
            fmt(previous["totals"]["balance"]),
            _delta(previous["delta_pct"]["balance"]),
        ],
    ]
    table = _table(summary, [width * 0.22, width * 0.28, width * 0.28, width * 0.22])
    balance_color = GOOD if totals["balance"] >= 0 else BAD
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 3), (1, 3), "Helvetica-Bold"),
                ("TEXTCOLOR", (1, 3), (1, 3), balance_color),
            ]
        )
    )
    story += [Paragraph("Resumen", styles["h2"]), table, Spacer(1, 4)]
    extras = [
        f"Gastos frecuentes: {fmt(totals['recurring_expense'])}",
        f"Gastos variables: {fmt(totals['variable_expense'])}",
    ]
    if savings is not None:
        extras.append(f"Tasa de ahorro: {format_number(savings, 1, settings.locale)} %")
    story.append(Paragraph(" · ".join(extras), styles["muted"]))

    # Gastos por categoría
    by_category = report["by_category"]
    story.append(Paragraph("Gastos por categoría", styles["h2"]))
    if not by_category:
        story.append(Paragraph("No hay gastos registrados en este mes.", styles["body"]))
    else:
        rows = [["Categoría", "Monto", "%", "vs. mes anterior"]]
        for item in by_category:
            rows.append(
                [
                    Paragraph(
                        f'<font color="{item["color"]}" size="13">•</font> {_safe(item["name"])}',
                        styles["cell"],
                    ),
                    fmt(item["current"]),
                    f"{format_number(item['share'], 1, settings.locale)} %",
                    _delta(item["delta_pct_previous"]),
                ]
            )
        table_width = width - PIE_COLUMN
        cat_table = _table(
            rows,
            [table_width * 0.32, table_width * 0.26, table_width * 0.14, table_width * 0.28],
        )
        pie = _pie(by_category)
        story.append(
            Table(
                [[cat_table, pie or ""]],
                colWidths=[table_width, PIE_COLUMN],
                style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)],
            )
        )

    # Presupuestos
    if budgets["items"]:
        story.append(Paragraph("Presupuestos", styles["h2"]))
        rows = [["Categoría", "Gastado", "Límite", "Uso", "Estado"]]
        for item in budgets["items"]:
            rows.append(
                [
                    Paragraph(_safe(item["name"]), styles["cell"]),
                    fmt(item["spent"]),
                    fmt(item["limit"]),
                    f"{format_number(item['pct'], 0, settings.locale)} %",
                    LEVELS[item["level"]],
                ]
            )
        budget_table = _table(
            rows, [width * 0.26, width * 0.20, width * 0.20, width * 0.12, width * 0.22]
        )
        colors_by_level = {"ok": GOOD, "warning": WARN, "over": BAD}
        budget_table.setStyle(
            TableStyle(
                [
                    ("TEXTCOLOR", (4, i + 1), (4, i + 1), colors_by_level[item["level"]])
                    for i, item in enumerate(budgets["items"])
                ]
            )
        )
        story.append(budget_table)

    # Mayores gastos
    top = _top_expenses(session, month, categories)
    if top:
        story.append(Paragraph("Mayores gastos del mes", styles["h2"]))
        rows = [["Fecha", "Descripción", "Categoría", "Monto"]]
        for expense, amount, category in top:
            rows.append(
                [
                    expense.date.strftime("%d/%m"),
                    Paragraph(_safe(expense.description), styles["cell"]),
                    Paragraph(_safe(category.name if category else "—"), styles["cell"]),
                    fmt(amount),
                ]
            )
        top_table = _table(rows, [width * 0.10, width * 0.42, width * 0.26, width * 0.22], 3)
        story.append(top_table)

    def footer(canvas: Any, document: Any) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        generated = dt.datetime.now(dt.UTC).strftime("%d/%m/%Y")
        canvas.drawString(document.leftMargin, 10 * mm, f"AppGastos · generado el {generated}")
        canvas.drawRightString(A4[0] - document.rightMargin, 10 * mm, f"Página {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
