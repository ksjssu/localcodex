"""Write a new PPTX with an editable byline, touching only the cover slide."""
import os
import shutil
from copy import copy
from pathlib import Path
from tempfile import NamedTemporaryFile
from unicodedata import east_asian_width
from zipfile import BadZipFile, ZipFile

from office import check_office
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.parts.slide import SlidePart
from pptx.util import Inches, Pt

_BYLINE = "Signal Lab Presenter"
_MAX_SIZE = 128 * 1024 * 1024


def _placement(slide, width, height, name):
    """Find room below the title or in a free strip near the bottom."""
    units = sum(1 if east_asian_width(c) in ("W", "F") else 0.75 for c in name)
    points = min(21, int(0.85 * width / Pt(1) / (units + 1)))
    if points < 12:
        raise ValueError("표지 너비에 비해 이름이 너무 깁니다.")
    w = min(int(width * 0.9), max(Inches(2), Pt(points * (units + 1))))
    h = Inches(0.55)
    x = (width - w) // 2
    start = int(height * 0.56)
    boxes = []
    for shape in slide.shapes:
        if shape.is_placeholder and shape.has_text_frame and not shape.text.strip():
            continue
        if None in (shape.top, shape.left, shape.width, shape.height):
            raise ValueError("표지 도형의 위치를 확인할 수 없습니다.")
        if shape.left >= x + w or shape.left + shape.width <= x:
            continue
        bottom = shape.top + shape.height
        boxes.append((shape.top, bottom))
        if shape.has_text_frame and shape.text.strip() and shape.top < height * 0.55:
            start = max(start, bottom)
    for top in [start, *(bottom + Inches(0.07) for _, bottom in sorted(boxes)), int(height * 0.86)]:
        if (height * 0.45 <= top and top + h < height * 0.96
                and all(top >= end or top + h <= begin for begin, end in boxes)):
            return x, top, w, h, points
    raise ValueError("표지에 이름을 배치할 빈 공간이 없습니다. 표지 구성을 확인하세요.")


def _edit(path, name):
    deck = Presentation(str(path))
    # Access the actual relationship before python-pptx renumbers reordered slides.
    order = deck._element.sldIdLst
    if order is None or not len(order):
        raise ValueError("슬라이드가 없습니다.")
    first = deck.part.related_part(order[0].rId)
    if not isinstance(first, SlidePart):
        raise TypeError("표지 슬라이드 연결을 확인하세요.")
    slide = first.slide
    part = str(first.partname).lstrip("/")
    if not part.startswith("ppt/slides/") or "/../" in part:
        raise ValueError("표지 슬라이드 경로를 확인하세요.")
    byline = None
    for shape in slide.shapes:
        if shape.has_text_frame:
            if shape.text.strip() == name:
                return part, None, "unchanged"
            if shape.name == _BYLINE:
                byline = shape
    if byline is not None:
        byline._element.getparent().remove(byline._element)
    x, y, w, h, size = _placement(slide, deck.slide_width, deck.slide_height, name)
    box = slide.shapes.add_textbox(x, y, w, h)
    box.name = _BYLINE
    frame = box.text_frame
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.word_wrap = False
    frame.margin_top = frame.margin_bottom = frame.margin_left = frame.margin_right = 0
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    para = frame.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    para.space_before = para.space_after = Pt(0)
    para.font.name, para.font.size, para.font.bold = "맑은 고딕", Pt(size), False
    para.font.color.rgb = RGBColor.from_string("3D5670")
    east_asian = OxmlElement("a:ea")
    east_asian.set("typeface", para.font.name)
    para.font._element.append(east_asian)
    para.text = name
    return part, first.blob, "updated" if byline is not None else "added"


def add_presenter(path: Path, name: str, output: Path) -> dict:
    """Add or replace the cover byline in a new file. Never overwrite an existing path."""
    if any(p.suffix.lower() != ".pptx" for p in (path, output)):
        raise ValueError("원본과 출력은 .pptx 파일이어야 합니다.")
    if not isinstance(name, str) or not name.isprintable() or not 1 <= len(name.strip()) <= 80:
        raise ValueError("발표자 이름은 한 줄로 1~80자를 입력하세요.")
    name = name.strip()
    if output.exists() or output.is_symlink():
        raise FileExistsError("출력 파일이 이미 있습니다. 다른 이름을 사용하세요.")
    if not path.is_file() or path.is_symlink() or path.stat().st_size > _MAX_SIZE:
        raise ValueError("일반 PPTX 파일을 지정하세요. 최대 크기는 128MB입니다.")
    check_office(path, [])
    with NamedTemporaryFile(dir=output.parent, suffix=".pptx") as temp:
        staged = Path(temp.name)
        try:
            part, xml, status = _edit(path, name)
            if xml is None:
                shutil.copyfile(path, staged)
            else:
                with ZipFile(path) as source, ZipFile(staged, "w") as target:
                    target.comment = source.comment
                    source.getinfo(part)
                    for entry in source.infolist():
                        with target.open(copy(entry), "w") as stream:
                            if entry.filename == part:
                                stream.write(xml)
                            else:
                                with source.open(entry) as data:
                                    shutil.copyfileobj(data, stream)
            check_office(staged, [name])
            with ZipFile(staged) as check:
                if check.testzip() is not None:
                    raise ValueError("저장한 PPTX의 무결성 검사에 실패했습니다.")
        except (BadZipFile, LookupError, SyntaxError, TypeError, AttributeError) as exc:
            raise ValueError("표지 또는 슬라이드 연결 정보를 읽을 수 없습니다.") from exc
        # Same-directory hard link publishes a validated file without any overwrite window.
        os.link(staged, output)
    return {"status": status, "name": name, "slide": 1, "slide_part": part, "output": str(output)}
