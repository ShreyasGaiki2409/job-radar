"""Write the ranked list to Excel."""
from openpyxl import Workbook
from openpyxl.styles import Font

COLUMNS = ["Score", "Company", "Title", "Location", "Source", "Flags", "URL"]


def _safe(value):
    """Postings are untrusted text: stop Excel from reading one as a formula."""
    text = str(value or "")
    return "'" + text if text[:1] in "=+-@" and text else text


def write_xlsx(jobs, path):
    book = Workbook()
    sheet = book.active
    sheet.title = "Jobs"
    sheet.append(COLUMNS)
    for job in jobs:
        sheet.append([job.score] + [_safe(v) for v in (
            job.company, job.title, job.location, job.source, ", ".join(job.flags), job.url)])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for letter, width in zip("ABCDEFG", (8, 26, 48, 18, 16, 30, 60)):
        sheet.column_dimensions[letter].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    book.save(path)
