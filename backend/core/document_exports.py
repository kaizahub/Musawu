from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from docx import Document
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from xml.sax.saxutils import escape


def render_export(title, headers, rows, fmt):
    if fmt == "xlsx":
        output = BytesIO()
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Report"
        sheet.append([title])
        sheet.append(headers)
        for cell in sheet[2]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="24445C")
        for row in rows:
            sheet.append([str(value) if value is not None else "" for value in row])
        sheet.freeze_panes = "A3"
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            letter = column[0].column_letter
            width = min(max(max(len(str(cell.value or "")) for cell in column) + 2, 12), 36)
            sheet.column_dimensions[letter].width = width
        workbook.save(output)
        return output.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"
    if fmt == "docx":
        output = BytesIO()
        document = Document()
        document.add_heading(title, 0)
        document.add_paragraph(f"Records: {len(rows)}")
        table = document.add_table(rows=1, cols=len(headers))
        table.style = "Light Shading Accent 1"
        for cell, value in zip(table.rows[0].cells, headers):
            cell.text = str(value)
        for row in rows:
            cells = table.add_row().cells
            for cell, value in zip(cells, row):
                cell.text = str(value if value is not None else "")
        document.save(output)
        return output.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=landscape(A4), rightMargin=24, leftMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(title), styles["Title"]), Spacer(1, 8), Paragraph(f"Records: {len(rows)}", styles["Normal"]), Spacer(1, 10)]
    data = [[Paragraph(escape(str(value)), styles["BodyText"]) for value in headers]]
    data.extend([[Paragraph(escape(str(value if value is not None else "")), styles["BodyText"]) for value in row] for row in rows])
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#24445C")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#CBD5E1")), ("VALIGN", (0,0), (-1,-1), "TOP"), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F1F5F9")])]))
    story.append(table)
    document.build(story)
    return output.getvalue(), "application/pdf", "pdf"
