import io
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether
)
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate
from reportlab.pdfgen import canvas as rl_canvas

from models.responses import ChroniclerReport

# ── Palette ────────────────────────────────────────────────────────────────────
DARK        = colors.HexColor("#0f172a")
DARK2       = colors.HexColor("#1e293b")
SLATE       = colors.HexColor("#334155")
MUTED       = colors.HexColor("#64748b")
BORDER      = colors.HexColor("#e2e8f0")
BG_ALT      = colors.HexColor("#f8fafc")
GREEN       = colors.HexColor("#16a34a")
GREEN_BG    = colors.HexColor("#dcfce7")
RED         = colors.HexColor("#dc2626")
RED_BG      = colors.HexColor("#fee2e2")
ORANGE      = colors.HexColor("#ea580c")
ORANGE_BG   = colors.HexColor("#ffedd5")
BLUE        = colors.HexColor("#2563eb")
BLUE_BG     = colors.HexColor("#dbeafe")
YELLOW_BG   = colors.HexColor("#fef9c3")
PURPLE      = colors.HexColor("#7c3aed")

STATUS_COLOR = {"PASSED": GREEN, "FAILED": RED, "MAX_ITERATIONS": ORANGE}
STATUS_BG    = {"PASSED": GREEN_BG, "FAILED": RED_BG, "MAX_ITERATIONS": ORANGE_BG}
SEVERITY_COLOR = {
    "critical": RED, "high": ORANGE, "medium": colors.HexColor("#ca8a04"), "low": BLUE
}
VULN_STATUS_COLOR = {"open": RED, "partial": ORANGE, "fixed": GREEN}
TREND_COLOR = {
    "improving": GREEN, "stagnating": ORANGE,
    "regressing": RED, "oscillating": colors.HexColor("#7c3aed")
}
MATURITY_COLOR = {
    "early": RED, "unstable": ORANGE, "stabilizing": BLUE, "robust": GREEN
}


def _styles():
    base = getSampleStyleSheet()

    def make(name, **kw):
        return ParagraphStyle(name, **kw)

    return {
        "title": make("rTitle",
            fontName="Helvetica-Bold", fontSize=24,
            textColor=DARK, spaceAfter=4, leading=30),
        "subtitle": make("rSubtitle",
            fontName="Helvetica", fontSize=11,
            textColor=MUTED, spaceAfter=12),
        "h1": make("rH1",
            fontName="Helvetica-Bold", fontSize=14,
            textColor=DARK, spaceBefore=18, spaceAfter=14,
            borderPadding=(0, 0, 4, 0)),
        "h2": make("rH2",
            fontName="Helvetica-Bold", fontSize=11,
            textColor=DARK2, spaceBefore=10, spaceAfter=4),
        "body": make("rBody",
            fontName="Helvetica", fontSize=9,
            textColor=SLATE, leading=14, spaceAfter=4),
        "small": make("rSmall",
            fontName="Helvetica", fontSize=8,
            textColor=MUTED, leading=11),
        "bullet": make("rBullet",
            fontName="Helvetica", fontSize=9,
            textColor=SLATE, leading=13,
            leftIndent=12, spaceAfter=3,
            bulletIndent=3),
        "tag": make("rTag",
            fontName="Helvetica-Bold", fontSize=8,
            textColor=colors.white, leading=10),
        "mono": make("rMono",
            fontName="Courier", fontSize=8,
            textColor=SLATE, leading=12),
        "center": make("rCenter",
            fontName="Helvetica", fontSize=9,
            textColor=SLATE, alignment=TA_CENTER),
        "center_bold": make("rCenterBold",
            fontName="Helvetica-Bold", fontSize=9,
            textColor=DARK, alignment=TA_CENTER),
    }


def _hr(color=BORDER, thickness=0.5):
    return HRFlowable(width="100%", thickness=thickness, color=color, spaceAfter=8, spaceBefore=4)


def _badge(text, bg, fg=colors.white, s=None):
    """Inline colored badge using a 1-cell table."""
    if s is None:
        s = ParagraphStyle("badge", fontName="Helvetica-Bold", fontSize=8,
                           textColor=fg, alignment=TA_CENTER)
    t = Table([[Paragraph(text, s)]], colWidths=[2.2*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("ROUNDEDCORNERS", [3]),
        ("PADDING", (0, 0), (-1, -1), 3),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def _section_header(text, st):
    """Section title with a left accent bar."""
    data = [[Paragraph(text, st["h1"])]]
    t = Table(data, colWidths=[17*cm])
    t.setStyle(TableStyle([
        ("LINEAFTER",   (0, 0), (0, 0), 0, colors.white),
        ("LINEBEFORE",  (0, 0), (0, 0), 4, BLUE),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING",  (0, 0), (-1, -1), 2),
    ]))
    return t


def _metric_row(items, st):
    """Render a row of metric boxes as a clean 2-row table: values on top, labels below."""
    col_w = 17*cm / len(items)

    val_row = []
    lbl_row = []
    for label, value, color in items:
        val_style = ParagraphStyle(f"mv_{label}", fontName="Helvetica-Bold", fontSize=18,
                                   textColor=color, alignment=TA_CENTER, leading=22)
        lbl_style = ParagraphStyle(f"ml_{label}", fontName="Helvetica", fontSize=8,
                                   textColor=MUTED, alignment=TA_CENTER, leading=10)
        val_row.append(Paragraph(str(value), val_style))
        lbl_row.append(Paragraph(label, lbl_style))

    t = Table(
        [val_row, lbl_row],
        colWidths=[col_w] * len(items),
        rowHeights=[1.2*cm, 0.6*cm],
    )
    # Build per-column border lines
    style_cmds = [
        ("ALIGN",          (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",         (0, 0), (-1, 0),  "BOTTOM"),
        ("VALIGN",         (0, 1), (-1, 1),  "TOP"),
        ("BACKGROUND",     (0, 0), (-1, -1), BG_ALT),
        ("TOPPADDING",     (0, 0), (-1, 0),  10),
        ("BOTTOMPADDING",  (0, 0), (-1, 0),  4),
        ("TOPPADDING",     (0, 1), (-1, 1),  0),
        ("BOTTOMPADDING",  (0, 1), (-1, 1),  8),
        ("LEFTPADDING",    (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",   (0, 0), (-1, -1), 4),
        ("BOX",            (0, 0), (-1, -1), 0.5, BORDER),
    ]
    # Vertical dividers between columns
    for i in range(1, len(items)):
        style_cmds.append(("LINEBEFORE", (i, 0), (i, -1), 0.5, BORDER))

    t.setStyle(TableStyle(style_cmds))
    return t


def _page_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(2*cm, 1.2*cm, "QA Audit Report — Confidential")
    canvas.drawRightString(A4[0] - 2*cm, 1.2*cm, f"Page {doc.page}")
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(2*cm, 1.5*cm, A4[0] - 2*cm, 1.5*cm)
    canvas.restoreState()


def generate_pdf(report: ChroniclerReport) -> bytes:
    buffer = io.BytesIO()
    st = _styles()

    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2.5*cm, bottomMargin=2.5*cm,
        onFirstPage=_page_footer,
        onLaterPages=_page_footer,
    )

    story = []
    status_color = STATUS_COLOR.get(report.final_status, MUTED)
    status_bg    = STATUS_BG.get(report.final_status, BG_ALT)

    # ── Cover ──────────────────────────────────────────────────────────────────
    story.append(Paragraph("QA Audit Report", st["title"]))

    # Status pill
    status_style = ParagraphStyle("sp", fontName="Helvetica-Bold", fontSize=12,
                                  textColor=status_color, alignment=TA_CENTER)
    pill = Table([[Paragraph(f"{report.final_status}  —  {report.total_iterations} iteration(s)", status_style)]],
                 colWidths=[17*cm])
    pill.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), status_bg),
        ("BOX",        (0, 0), (-1, -1), 1, status_color),
        ("PADDING",    (0, 0), (-1, -1), 8),
        ("ROUNDEDCORNERS", [4]),
    ]))
    story.append(pill)
    story.append(Spacer(1, 16))

    # ── Metrics ────────────────────────────────────────────────────────────────
    maturity_color = MATURITY_COLOR.get(report.final_assessment.maturity, MUTED)
    prod_color = GREEN if report.final_assessment.production_ready else RED
    prod_label = "YES" if report.final_assessment.production_ready else "NO"

    story.append(_metric_row([
        ("Total Iterations",  report.total_iterations,          BLUE),
        ("Vulnerabilities",   len(report.vulnerabilities),      RED),
        ("Recommendations",   len(report.recommendations),      GREEN),
        ("Maturity",          report.final_assessment.maturity.upper(), maturity_color),
        ("Prod Ready",        prod_label,                       prod_color),
    ], st))
    story.append(Spacer(1, 20))
    story.append(_hr(BORDER, 1))

    # ── Final Assessment ───────────────────────────────────────────────────────
    story.append(_section_header("Final Assessment", st))
    story.append(Paragraph(report.final_assessment.summary, st["body"]))
    story.append(Spacer(1, 6))

    if report.final_assessment.blockers:
        story.append(Paragraph("<b>Key Blockers</b>", st["h2"]))
        for b in report.final_assessment.blockers:
            story.append(Paragraph(f"<bullet>&bull;</bullet> {b}", st["bullet"]))
    story.append(Spacer(1, 12))

    # ── Convergence ────────────────────────────────────────────────────────────
    story.append(_section_header("Convergence Analysis", st))
    trend_color = TREND_COLOR.get(report.convergence.trend, MUTED)

    scores_str = "  ->  ".join(str(s) for s in report.convergence.score_evolution)
    hdr_s = ParagraphStyle("ch", fontName="Helvetica-Bold", fontSize=9,
                           textColor=colors.white, alignment=TA_CENTER)
    conv_data = [
        [Paragraph("Trend", hdr_s),
         Paragraph("Score Evolution", hdr_s)],
        [Paragraph(report.convergence.trend.upper(),
                   ParagraphStyle("tr", fontName="Helvetica-Bold", fontSize=13,
                                  textColor=trend_color, alignment=TA_CENTER)),
         Paragraph(scores_str,
                   ParagraphStyle("sc", fontName="Courier-Bold", fontSize=10,
                                  textColor=SLATE, alignment=TA_CENTER, leading=16))],
    ]
    conv_t = Table(conv_data, colWidths=[4*cm, 13*cm])
    conv_t.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0), DARK2),
        ("TEXTCOLOR",   (0, 0), (-1, 0), colors.white),
        ("BACKGROUND",  (0, 1), (-1, 1), BG_ALT),
        ("BOX",         (0, 0), (-1, -1), 0.5, BORDER),
        ("INNERGRID",   (0, 0), (-1, -1), 0.5, BORDER),
        ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING",     (0, 0), (-1, -1), 8),
    ]))
    story.append(conv_t)
    story.append(Spacer(1, 8))
    story.append(Paragraph(report.convergence.assessment, st["body"]))
    story.append(Spacer(1, 12))

    # ── Vulnerabilities ────────────────────────────────────────────────────────
    story.append(PageBreak())
    story.append(_section_header(f"Vulnerabilities ({len(report.vulnerabilities)})", st))

    hdr_style = ParagraphStyle("vh", fontName="Helvetica-Bold", fontSize=8,
                               textColor=colors.white, alignment=TA_CENTER)
    cell_style = ParagraphStyle("vc", fontName="Helvetica", fontSize=8,
                                textColor=SLATE, leading=11)
    center_cell = ParagraphStyle("vcc", fontName="Helvetica", fontSize=8,
                                 textColor=SLATE, alignment=TA_CENTER)

    vuln_rows = [[
        Paragraph("ID", hdr_style),
        Paragraph("Category", hdr_style),
        Paragraph("Status", hdr_style),
        Paragraph("Iter", hdr_style),
        Paragraph("Description", hdr_style),
    ]]

    for v in report.vulnerabilities:
        sc = VULN_STATUS_COLOR.get(v.status, MUTED)
        status_p = Paragraph(
            f'<font color="#{sc.hexval()[2:]}"><b>{v.status.upper()}</b></font>',
            center_cell
        )
        vuln_rows.append([
            Paragraph(f"<b>{v.id}</b>", cell_style),
            Paragraph(v.category, cell_style),
            status_p,
            Paragraph(str(v.iteration_found), center_cell),
            Paragraph(v.description, cell_style),
        ])

    vuln_t = Table(vuln_rows, colWidths=[1.8*cm, 2.4*cm, 1.9*cm, 1*cm, 9.9*cm],
                   repeatRows=1)
    row_bgs = []
    for i in range(1, len(vuln_rows)):
        bg = RED_BG if report.vulnerabilities[i-1].status == "open" else (
             YELLOW_BG if report.vulnerabilities[i-1].status == "partial" else GREEN_BG)
        row_bgs.append(("BACKGROUND", (0, i), (-1, i), bg))

    vuln_t.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0), DARK2),
        ("BOX",         (0, 0), (-1, -1), 0.5, BORDER),
        ("INNERGRID",   (0, 0), (-1, -1), 0.3, BORDER),
        ("VALIGN",      (0, 0), (-1, -1), "TOP"),
        ("PADDING",     (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_ALT]),
    ] + row_bgs))
    story.append(vuln_t)
    story.append(Spacer(1, 12))

    # ── Problematic Files ──────────────────────────────────────────────────────
    story.append(_section_header("Most Problematic Files", st))
    sev_order = ["critical", "high", "medium", "low"]
    sorted_files = sorted(report.problematic_files,
                          key=lambda f: sev_order.index(f.severity) if f.severity in sev_order else 99)

    for f in sorted_files:
        sc = SEVERITY_COLOR.get(f.severity, MUTED)
        sev_style = ParagraphStyle("fs", fontName="Helvetica-Bold", fontSize=8,
                                   textColor=colors.white, alignment=TA_CENTER)
        header_row = [[
            Paragraph(f.severity.upper(), sev_style),
            Paragraph(f"<b>{f.file_path}</b>", st["body"]),
            Paragraph(f"{f.failure_count} failure(s)", st["small"]),
        ]]
        reasons = [[
            Paragraph("", st["small"]),
            Paragraph("<br/>".join(f"- {r}" for r in f.reasons),
                      ParagraphStyle("fr", fontName="Helvetica", fontSize=8,
                                     textColor=SLATE, leading=12)),
            Paragraph("", st["small"]),
        ]]
        ft = Table(header_row + reasons, colWidths=[2*cm, 12*cm, 3*cm])
        ft.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (0, 0), sc),
            ("BACKGROUND",    (1, 0), (-1, 0), DARK2 if f.severity == "critical" else BG_ALT),
            ("TEXTCOLOR",     (1, 0), (-1, 0), colors.white if f.severity == "critical" else DARK),
            ("BACKGROUND",    (0, 1), (-1, 1), colors.white),
            ("BOX",           (0, 0), (-1, -1), 0.5, BORDER),
            ("INNERGRID",     (0, 0), (-1, -1), 0.3, BORDER),
            ("VALIGN",        (0, 0), (-1, -1), "TOP"),
            ("ALIGN",         (0, 0), (0, -1), "CENTER"),
            ("PADDING",       (0, 0), (-1, -1), 6),
        ]))
        story.append(ft)
        story.append(Spacer(1, 6))

    # ── Refactor Effectiveness ─────────────────────────────────────────────────
    if report.refactor_effectiveness:
        story.append(PageBreak())
        story.append(_section_header("Refactor Effectiveness", st))
        re = report.refactor_effectiveness
        story.append(Paragraph(re.summary, st["body"]))
        story.append(Spacer(1, 8))

        sections = [
            ("Successful Fixes",   re.successful_fixes,      GREEN,  GREEN_BG),
            ("Ineffective",        re.ineffective_refactors,  RED,    RED_BG),
            ("Over-engineering",   re.over_engineering,       ORANGE, ORANGE_BG),
        ]
        eff_rows = []
        for label, items, color, bg in sections:
            if not items:
                continue
            label_style = ParagraphStyle("el", fontName="Helvetica-Bold", fontSize=9,
                                         textColor=color)
            content = "<br/>".join(f"- {x}" for x in items)
            content_style = ParagraphStyle("ec", fontName="Helvetica", fontSize=8,
                                           textColor=SLATE, leading=12)
            eff_rows.append([
                Paragraph(label, label_style),
                Paragraph(content, content_style),
            ])

        if eff_rows:
            et = Table(eff_rows, colWidths=[4*cm, 13*cm])
            et.setStyle(TableStyle([
                ("BOX",       (0, 0), (-1, -1), 0.5, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, BORDER),
                ("VALIGN",    (0, 0), (-1, -1), "TOP"),
                ("PADDING",   (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [GREEN_BG, RED_BG, ORANGE_BG]),
            ]))
            story.append(et)
        story.append(Spacer(1, 12))

    # ── Failure Patterns, Systemic Weaknesses, Recommendations ────────────────
    story.append(PageBreak())

    two_col_sections = [
        ("Failure Patterns",    report.failure_patterns,     RED_BG),
        ("Systemic Weaknesses", report.systemic_weaknesses,  ORANGE_BG),
        ("Recommendations",     report.recommendations,      BLUE_BG),
    ]

    for title, items, bg in two_col_sections:
        story.append(_section_header(title, st))
        if not items:
            story.append(Paragraph("None identified.", st["body"]))
        else:
            rows = [[Paragraph(f"<bullet>&bull;</bullet> {item}",
                               ParagraphStyle("bi", fontName="Helvetica", fontSize=9,
                                              textColor=DARK2, leading=13,
                                              leftIndent=8, spaceAfter=3))]
                    for item in items]
            bt = Table(rows, colWidths=[17*cm])
            bt.setStyle(TableStyle([
                ("BACKGROUND",  (0, 0), (-1, -1), bg),
                ("BOX",         (0, 0), (-1, -1), 0.5, BORDER),
                ("INNERGRID",   (0, 0), (-1, -1), 0.3, BORDER),
                ("PADDING",     (0, 0), (-1, -1), 6),
                ("VALIGN",      (0, 0), (-1, -1), "TOP"),
            ]))
            story.append(bt)
        story.append(Spacer(1, 12))

    # ── Iteration Timeline ─────────────────────────────────────────────────────
    story.append(PageBreak())
    story.append(_section_header("Iteration Timeline", st))

    for it in report.iteration_timeline:
        has_errors = it.errors and it.errors.strip().lower() not in ("none", "")
        accent = RED if has_errors else GREEN
        status_label = "FAILED" if has_errors else "PASSED"

        header = Table([[
            Paragraph(status_label,
                      ParagraphStyle("il", fontName="Helvetica-Bold", fontSize=9,
                                     textColor=colors.white, alignment=TA_CENTER)),
            Paragraph(f"<b>Iteration {it.iteration}</b>",
                      ParagraphStyle("ih", fontName="Helvetica-Bold", fontSize=10,
                                     textColor=DARK)),
            Paragraph(it.impact,
                      ParagraphStyle("ii", fontName="Helvetica", fontSize=9,
                                     textColor=MUTED)),
        ]], colWidths=[2*cm, 4*cm, 11*cm])
        header.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), accent),
            ("BACKGROUND", (1, 0), (-1, 0), BG_ALT),
            ("BOX",        (0, 0), (-1, -1), 0.5, BORDER),
            ("INNERGRID",  (0, 0), (-1, -1), 0.3, BORDER),
            ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN",      (0, 0), (0, 0),   "CENTER"),
            ("PADDING",    (0, 0), (-1, -1), 7),
        ]))

        body_rows = []
        if has_errors:
            body_rows.append([
                Paragraph("<b>Errors</b>", st["small"]),
                Paragraph(it.errors, st["body"])
            ])
        body_rows.append([
            Paragraph("<b>Root Cause</b>", st["small"]),
            Paragraph(it.root_cause, st["body"])
        ])
        if it.planned_changes:
            body_rows.append([
                Paragraph("<b>Planned</b>", st["small"]),
                Paragraph("<br/>".join(f"- {c}" for c in it.planned_changes), st["body"])
            ])
        if it.actual_changes:
            body_rows.append([
                Paragraph("<b>Actual</b>", st["small"]),
                Paragraph("<br/>".join(f"- {c}" for c in it.actual_changes), st["body"])
            ])

        if body_rows:
            bt = Table(body_rows, colWidths=[2.5*cm, 14.5*cm])
            bt.setStyle(TableStyle([
                ("BACKGROUND",  (0, 0), (0, -1), BG_ALT),
                ("BOX",         (0, 0), (-1, -1), 0.5, BORDER),
                ("INNERGRID",   (0, 0), (-1, -1), 0.3, BORDER),
                ("VALIGN",      (0, 0), (-1, -1), "TOP"),
                ("PADDING",     (0, 0), (-1, -1), 6),
                ("ALIGN",       (0, 0), (0, -1), "RIGHT"),
            ]))
            block = KeepTogether([header, bt])
        else:
            block = KeepTogether([header])

        story.append(block)
        story.append(Spacer(1, 10))

    doc.build(story)
    return buffer.getvalue()