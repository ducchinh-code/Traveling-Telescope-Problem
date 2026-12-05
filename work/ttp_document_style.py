from pathlib import Path
import re
import sys
from urllib.parse import urlencode

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


DEFAULT_OUT = Path(__file__).resolve().parents[1] / "outputs" / "De-tai-toi-uu-lich-quan-sat-ngoai-hanh-tinh-Ha-Noi.docx"
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_OUT
FONT = "Aptos"
INK = RGBColor.from_string("222831")
MUTED = RGBColor.from_string("485665")
BLUE = "253C54"
doc = Document()
doc.core_properties.title = "Tối ưu hóa lựa chọn và lập lịch quan sát ngoại hành tinh"
doc.core_properties.subject = "Đề cương thuyết trình môn Tối ưu rời rạc"
doc.core_properties.author = ""
doc.core_properties.keywords = "Quy hoạch nguyên; MILP; ngoại hành tinh; quá cảnh"


def xml(tag, attrs=None, body=None):
    element = OxmlElement(tag)
    for key, value in (attrs or {}).items():
        element.set(qn(key), str(value))
    if body is not None:
        element.text = body
    return element


def setup_style(name, size, before=0, after=0, color=INK, bold=False, keep=False):
    try:
        style = doc.styles[name]
    except KeyError:
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.color.rgb = color
    style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.rFonts
    for attribute in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{attribute}"), None)
    rpr.append(xml("w:lang", {"w:val": "vi-VN"}))
    pf = style.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.16
    pf.keep_with_next = keep
    if name in ("Title", "Subtitle"):
        style.font.italic = False
        pf.left_indent = Pt(0)
        pf.right_indent = Pt(0)
        for border in style.element.xpath("./w:pPr/w:pBdr"):
            border.getparent().remove(border)
    return style


setup_style("Normal", 11.5, after=8)
setup_style("Title", 29, after=10, color=RGBColor(0, 0, 0), bold=True, keep=True).paragraph_format.line_spacing = 1.07
setup_style("Subtitle", 13, after=15, color=RGBColor(0, 0, 0), keep=True)
setup_style("Heading 1", 22, after=10, color=RGBColor(0, 0, 0), bold=True, keep=True)
setup_style("Heading 2", 13, before=10, after=4, color=RGBColor(0, 0, 0), bold=True, keep=True)
setup_style("Heading 3", 11.5, before=7, after=4, color=RGBColor(0, 0, 0), bold=True, keep=True)
setup_style("Table Body", 10.5).paragraph_format.line_spacing = 1.12
setup_style("Report Caption", 10, before=8, after=4, color=MUTED, keep=True)
setup_style("Report Note", 10.5, before=6, after=5, color=MUTED)
setup_style("Equation Line", 12, before=0, after=3).paragraph_format.left_indent = Inches(0.18)
setup_style("Math Explanation", 11, after=6)
setup_style("Reference Entry", 10.5, after=8).paragraph_format.line_spacing = 1.17
setup_style("Footer", 9, color=MUTED)

sec = doc.sections[0]
sec.page_width = Inches(8.5)
sec.page_height = Inches(11)
sec.top_margin = Inches(.72)
sec.bottom_margin = Inches(.67)
sec.left_margin = Inches(.85)
sec.right_margin = Inches(.85)
sec.footer_distance = Inches(.33)
footer = sec.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
footer._p.append(xml("w:fldSimple", {"w:instr": "PAGE"}))


def rich(p, value):
    for index, part in enumerate(value.split("**")):
        if part:
            p.add_run(part).bold = True if index % 2 else None
    return p


def para(value, style=None):
    return rich(doc.add_paragraph(style=style), value)


def h2(value):
    doc.add_heading(value, 2)


def page(title):
    p = doc.add_heading(title, 1)
    p.paragraph_format.page_break_before = True


def link(p, label, url):
    target = p.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    el = xml("w:hyperlink", {"r:id": target, "w:history": "1"})
    run = xml("w:r")
    rpr = xml("w:rPr")
    rpr.extend([xml("w:color", {"w:val": "194F76"}), xml("w:u", {"w:val": "single"})])
    run.extend([rpr, xml("w:t", body=label)])
    el.append(run)
    p._p.append(el)


def table(headers, rows, widths, centered=()):
    tb = doc.add_table(rows=1, cols=len(headers))
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False
    for column, width in zip(tb.columns, widths):
        column.width = Inches(width)
    pr = tb._tbl.tblPr
    borders = xml("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(xml(f"w:{edge}", {"w:val": "single", "w:sz": 5, "w:color": "D9D9D9"}))
    pr.insert_element_before(borders, "w:tblLayout", "w:tblCellMar", "w:tblLook")
    margins = xml("w:tblCellMar")
    for edge, size in (("top", 80), ("left", 115), ("bottom", 80), ("right", 115)):
        margins.append(xml(f"w:{edge}", {"w:w": size, "w:type": "dxa"}))
    pr.insert_element_before(margins, "w:tblLook")
    look = pr.find(qn("w:tblLook"))
    for attribute in list(look.attrib):
        if attribute != qn("w:val"):
            del look.attrib[attribute]
    for row_num, values in enumerate([headers, *rows]):
        row = tb.rows[0] if row_num == 0 else tb.add_row()
        properties = row._tr.get_or_add_trPr()
        properties.append(xml("w:cantSplit"))
        if row_num == 0:
            properties.append(xml("w:tblHeader"))
        fill = BLUE if row_num == 0 else ("F3F7FA" if row_num % 2 == 0 else "FFFFFF")
        for col, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Inches(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell._tc.get_or_add_tcPr().insert_element_before(
                xml("w:shd", {"w:fill": fill, "w:val": "clear"}), "w:vAlign"
            )
            p = cell.paragraphs[0]
            p.style = doc.styles["Table Body"]
            if col in centered:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            rich(p, value)
            if row_num == 0:
                for r in p.runs:
                    r.bold = True
                    r.font.color.rgb = RGBColor(255, 255, 255)
    return tb


def math_run(value, normal=False):
    run = xml("m:r")
    if normal:
        pr = xml("m:rPr")
        pr.append(xml("m:sty", {"m:val": "p"}))
        run.append(pr)
    text = xml("m:t", body=value)
    text.set(qn("xml:space"), "preserve")
    run.append(text)
    return run


def equation(value):
    p = doc.add_paragraph(style="Equation Line")
    p.paragraph_format.keep_with_next = True
    node = xml("m:oMath")
    for match in re.finditer(r"([A-Za-zΣτ])_\{([^}]+)\}|\[([^]]+)\]|([^\[A-Za-zΣτ]+|[A-Za-zΣτ])", value):
        base, index, upright, plain = match.groups()
        if base:
            term = xml("m:sSub")
            expr, sub = xml("m:e"), xml("m:sub")
            expr.append(math_run(base, normal=base == "Σ"))
            sub.append(math_run(index))
            term.extend((expr, sub))
            node.append(term)
        else:
            node.append(math_run(upright or plain, normal=bool(upright)))
    p._p.append(node)
    return p



