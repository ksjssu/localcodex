"""Render a metrics.evaluate result to a self-contained Office report in memory."""
from io import BytesIO
from unicodedata import east_asian_width

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from metrics import METRICS
from pptx import Presentation
from pptx.dml.color import RGBColor as SlideColor
from pptx.enum.text import MSO_ANCHOR
from pptx.util import Inches
from xlsxwriter import Workbook

NAVY, TEAL, PALE, WHITE, MUTED = "132E4B", "007C78", "EAF4F4", "FFFFFF", "4C637B"
FONT = "맑은 고딕"
TITLE = "라우팅 실험 비교"
NOTE = "같은 시나리오의 공통 시드만 비교했습니다. 변화량은 후보에서 기준을 뺀 값이며 통계적 유의성은 검정하지 않았습니다."
HEADERS = ["지표", "쌍", "기준 평균", "후보 평균", "변화량", "표준편차", "방향"]


def _short(text, width=40):
    used = 0
    for i, char in enumerate(text):
        used += 2 if east_asian_width(char) in "WFA" else 1
        if used > width:
            return text[:i] + "…"
    return text


def _values(pair):
    for key, (label, scale, unit, _) in METRICS.items():
        stat = pair["metrics"][key]
        numbers = [stat.get(k) for k in ("baseline_mean", "candidate_mean", "delta", "delta_sd")]
        yield label, stat, unit, [v * scale if v is not None else None for v in numbers]


def _grid(pair):
    yield HEADERS
    for label, stat, unit, numbers in _values(pair):
        values = ["—" if x is None else format(x, "+.5g" if i == 2 else ".5g") + (unit if i > 1 else "")
                  for i, x in enumerate(numbers)]
        yield [label, str(stat["n"]), *values, stat["direction"]]


def _note(pair):
    count = len(pair["seeds"])
    if not count:
        return "공통 시드가 없어 지표를 비교할 수 없습니다."
    parts = [f"공통 시드 {count}개"]
    skipped = len(pair["baseline_only"]) + len(pair["candidate_only"])
    if skipped:
        parts.append(f"불일치 {skipped}개 제외")
    if pair["metrics"]["latency_avg"]["n"] < count:
        parts.append("미전달 쌍은 지연·오버헤드에서 제외")
    if pair["tradeoff"]:
        parts.append("개선·악화 지표가 공존합니다.")
    return "  ·  ".join(parts)


def _warnings(data):
    n = len(data["warnings"])
    return f"  ·  비교 대상 또는 기준 누락 {n}건" if n else ""


def _word(data, stream):
    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = Cm(2)
    style = doc.styles["Normal"]
    style.font.name, style.font.size = FONT, Pt(10)
    style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    def line(paragraph, text, size=10, color=NAVY, bold=False):
        run = paragraph.add_run(text)
        run.font.size, run.font.color.rgb, run.bold = Pt(size), RGBColor.from_string(color), bold

    for index, pair in enumerate(data["comparisons"], 1):
        if index > 1:
            doc.add_page_break()
        line(doc.add_paragraph(), f"실험 보고서    /    {index:02d}     ·     입력 {data['row_count']}행" +
             _warnings(data), 10, TEAL, True)
        line(doc.add_paragraph(), TITLE, 24, NAVY, True)
        line(doc.add_paragraph(), _short(pair["scenario"], 74), 15, TEAL, True)
        line(doc.add_paragraph(), f"기준    {_short(data['baseline'], 70)}")
        line(doc.add_paragraph(), f"후보    {_short(pair['candidate'], 70)}")
        table = doc.add_table(rows=0, cols=len(HEADERS))
        table.autofit = False
        for column, width in zip(table.columns, [3.2, 1.2, 2.6, 2.6, 2.8, 2.8, 1.8], strict=True):
            column.width = Cm(width)
        for ri, values in enumerate(_grid(pair)):
            row = table.add_row()
            row.height = Cm(1.05)
            for ci, (cell, text) in enumerate(zip(row.cells, values, strict=True)):
                bg = OxmlElement("w:shd")
                bg.set(qn("w:fill"), NAVY if not ri else PALE if ri % 2 else "F5F8FB")
                cell._tc.get_or_add_tcPr().append(bg)
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(6)
                line(p, text, 8.5, WHITE if not ri else TEAL if ci == 4 else NAVY, not ri or ci == 4)
        line(doc.add_paragraph(), _note(pair), 10, TEAL, True)
        line(doc.add_paragraph(), "비교 방법", 13, NAVY, True)
        line(doc.add_paragraph(), NOTE, 10, MUTED)
        line(doc.add_paragraph(), "전달률은 높을수록, 지연과 오버헤드는 낮을수록 좋습니다. "
             "표준편차는 시드별 변화량의 표본 표준편차이며 두 쌍 미만에서는 표시하지 않습니다.", 10, MUTED)
    doc.save(stream)


def _excel(data, stream):
    options = {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    with Workbook(stream, options) as book:
        sheet = book.add_worksheet("라우팅 비교")
        sheet.hide_gridlines(2)
        sheet.freeze_panes(4, 2)
        sheet.set_landscape()
        sheet.fit_to_pages(1, 0)
        sheet.repeat_rows(0, 3)

        def fmt(bg, ink=NAVY, size=10, bold=False, **extras):
            return book.add_format({"font_name": FONT, "font_size": size, "bg_color": "#" + bg,
                                    "font_color": "#" + ink, "bold": bold, "valign": "vcenter", **extras})

        columns = ["시나리오", "후보", *HEADERS, "승", "무", "패", "비교 조건"]
        for idx, width in enumerate([24, 25, 21, 8, 16, 16, 17, 17, 13, 8, 8, 8, 55]):
            sheet.set_column(idx, idx, width)
        for i, (text, style, height) in enumerate([
                (TITLE, fmt(NAVY, WHITE, 17, True), 36),
                ("기준  ·  " + _short(data["baseline"], 80) + _warnings(data), fmt(PALE, TEAL, 11, True), 27),
                (NOTE, fmt(WHITE, MUTED), 25)]):
            sheet.merge_range(i, 0, i, len(columns) - 1, text, style)
            sheet.set_row(i, height)
        sheet.write_row(3, 0, columns, fmt(TEAL, WHITE, bold=True))
        sheet.set_row(3, 27)
        bands = [fmt(c, text_wrap=True) for c in (WHITE, PALE)]
        decimals = [fmt(c, num_format="#,##0.000") for c in (WHITE, PALE)]
        changes = [fmt(c, TEAL, bold=True, num_format="+0.000;-0.000;0.000") for c in (WHITE, PALE)]
        r = 4
        for i, pair in enumerate(data["comparisons"]):
            band = i % 2
            for label, stat, _, nums in _values(pair):
                sheet.set_row(r, 44)
                sheet.write_row(r, 0, [_short(pair["scenario"], 48), _short(pair["candidate"], 48),
                                       label, stat["n"]], bands[band])
                for j, number in enumerate(nums):
                    sheet.write(r, 4 + j, number, changes[band] if j == 2 else decimals[band])
                sheet.write_row(r, 8, [stat["direction"], stat.get("wins"), stat.get("ties"),
                                       stat.get("losses"), _note(pair)], bands[band])
                r += 1
        sheet.autofilter(3, 0, r - 1, len(columns) - 1)
        sheet.merge_range(r, 0, r, len(columns) - 1,
                          "전달률 변화량과 표준편차 단위는 %p입니다. 승·무·패는 후보 기준이며 빈 셀은 계산할 수 없는 값입니다.",
                          fmt(WHITE, MUTED))
        sheet.set_row(r, 24)
        chart_rows = [pair for pair in data["comparisons"] if pair["seeds"]]
        if chart_rows:
            chart_sheet = book.add_worksheet("전달률 차트")
            chart_sheet.hide_gridlines(2)
            chart_sheet.set_column("A:A", 57)
            chart_sheet.set_column("B:C", 24)
            chart_sheet.write_row(0, 0, ["시나리오  /  후보", "기준 전달률 (%)", "후보 전달률 (%)"],
                                  fmt(NAVY, WHITE, bold=True))
            chart_sheet.set_row(0, 28)
            for i, pair in enumerate(chart_rows, 1):
                item = pair["metrics"]["delivery_prob"]
                name = _short(pair["scenario"], 23) + " / " + _short(pair["candidate"], 24)
                chart_sheet.write_string(i, 0, name, bands[i % 2])
                chart_sheet.write_row(i, 1, [item["baseline_mean"] * 100, item["candidate_mean"] * 100],
                                      decimals[i % 2])
                chart_sheet.set_row(i, 22)
            chart = book.add_chart({"type": "bar"})
            end = min(len(chart_rows), 8)
            for col, color, label in [(1, NAVY, "기준"), (2, TEAL, "후보")]:
                chart.add_series({"name": label, "categories": [chart_sheet.name, 1, 0, end, 0],
                                  "values": [chart_sheet.name, 1, col, end, col],
                                  "fill": {"color": "#" + color}, "border": {"none": True},
                                  "data_labels": {"value": True, "num_format": "0.0"}})
            chart.set_title({"name": "공통 시드 평균 전달률 (%)" + (" · 첫 8개 비교" if end < len(chart_rows) else "")})
            chart.set_x_axis({"min": 0, "max": 100, "major_unit": 20})
            chart.set_legend({"position": "bottom"})
            chart.set_size({"width": 750, "height": max(305, end * 65)})
            chart_sheet.insert_chart(len(chart_rows) + 2, 0, chart)


def _slides(data, stream):
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)

    def block(slide, x, y, w, h, text, size, *, ink=NAVY, fill=None, bold=False):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        if fill:
            box.fill.solid()
            box.fill.fore_color.rgb = SlideColor.from_string(fill)
        tf = box.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.text = text
        p.font.name, p.font.size, p.font.bold = FONT, Pt(size), bold
        p.font.color.rgb = SlideColor.from_string(ink)

    for i, pair in enumerate(data["comparisons"], 1):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        block(slide, 0, 0, 13.333, .12, "", 1, fill=TEAL)
        block(slide, .55, .36, 12.2, .36, f"{TITLE}    /    {i:02d}" + _warnings(data), 13, ink=TEAL, bold=True)
        block(slide, .55, .91, 12.2, .69, _short(pair["scenario"], 47), 30, bold=True)
        block(slide, .55, 1.78, 6.05, .56, "기준    " + _short(data["baseline"], 34), 15, ink=MUTED)
        block(slide, 6.6, 1.78, 6.15, .56, "후보    " + _short(pair["candidate"], 34), 15, ink=TEAL, bold=True)
        for ri, values in enumerate(_grid(pair)):
            x = .55
            for ci, (text, width) in enumerate(zip(values, [2.5, .78, 1.78, 1.78, 2.02, 1.97, 1.4], strict=True)):
                block(slide, x, 2.56 + .71 * ri, width, .7, text, 12 if len(text) > 10 else 14,
                      ink=WHITE if not ri else TEAL if ci == 4 else NAVY,
                      fill=NAVY if not ri else PALE if ri % 2 else "F5F8FB", bold=not ri or ci == 4)
                x += width
        block(slide, .55, 5.65, 12.25, .62, _note(pair), 14, ink=TEAL, bold=True)
        block(slide, .55, 6.5, 12.25, .55, NOTE, 12, ink=MUTED)
    deck.save(stream)


def export_report(evaluation: dict, fmt: str) -> bytes:
    """Return one local Office file for an already validated routing evaluation."""
    writers = {"docx": _word, "xlsx": _excel, "pptx": _slides}
    if fmt not in writers:
        raise ValueError("출력 형식은 docx, xlsx, pptx 중 하나여야 합니다.")
    if not evaluation.get("comparisons"):
        raise ValueError("내보낼 비교 결과가 없습니다.")
    stream = BytesIO()
    writers[fmt](evaluation, stream)
    return stream.getvalue()
