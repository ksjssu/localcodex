"""Check the visible text and required OOXML parts of a generated Office file."""
import posixpath
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile

_MAIN = {".docx": "word/document.xml", ".pptx": "ppt/presentation.xml", ".xlsx": "xl/workbook.xml"}
_MAX_PART = 16 * 1024 * 1024


class _Builder(ET.TreeBuilder):
    def doctype(self, *args):
        raise ValueError("DTD가 포함된 XML은 지원하지 않습니다.")


def _xml(archive, name, expected):
    if archive.getinfo(name).file_size > _MAX_PART:
        raise ValueError("문서의 XML 크기가 검사 한도를 넘었습니다.")
    root = ET.fromstring(archive.read(name), parser=ET.XMLParser(target=_Builder()))
    if root.tag.split("}")[-1] != expected:
        raise ValueError("문서의 XML 구조가 잘못되었습니다.")
    return root


def _text(node):
    return "".join(t.text or "" for t in node.findall(".//{*}t"))


def _contents(archive, main):
    _xml(archive, "[Content_Types].xml", "Types")
    folder, filename = main.split("/")
    root = _xml(archive, main, filename[:-4])
    if folder == "word":
        body = root.find("{*}body")
        if body is None:
            raise ValueError("Word 본문이 없습니다.")
        return "Word 본문", {_text(p) for p in body.findall(".//{*}p")}

    slides = folder == "ppt"
    refs = root.findall("{*}sldIdLst/{*}sldId" if slides else "{*}sheets/{*}sheet")
    if not refs:
        raise ValueError("슬라이드 또는 시트가 없습니다.")
    rels = _xml(archive, f"{folder}/_rels/{filename}.rels", "Relationships")
    targets = {r.get("Id"): r.attrib["Target"] for r in rels if r.get("TargetMode") != "External"}
    shared = []
    if not slides and "xl/sharedStrings.xml" in archive.namelist():
        shared = [_text(s) for s in _xml(archive, "xl/sharedStrings.xml", "sst").findall("{*}si")]
    parts, texts = set(), set()
    for ref in refs:
        rid = next(k for k in ref.attrib if k.endswith("}id"))
        target = targets[ref.attrib[rid]]
        part = posixpath.normpath(posixpath.join(folder, target)).lstrip("/")
        if part in parts or not part.startswith("ppt/slides/" if slides else "xl/worksheets/"):
            raise ValueError("슬라이드 또는 시트 연결이 잘못되었습니다.")
        parts.add(part)
        node = _xml(archive, part, "sld" if slides else "worksheet")
        if slides:
            if node.get("show") not in ("0", "false"):
                texts.update(_text(p) for p in node.findall(".//{*}p"))
        elif ref.get("state", "visible") == "visible":
            for cell in node.findall(".//{*}sheetData/{*}row/{*}c"):
                value = cell.findtext("{*}v", "")
                if cell.get("t") == "s":
                    if not value.isdecimal():
                        raise ValueError("Excel 공유 문자열 번호가 잘못되었습니다.")
                    value = shared[int(value)]
                texts.add(_text(cell) if cell.get("t") == "inlineStr" else value)
    return (f"슬라이드 {len(parts)}장" if slides else f"시트 {len(parts)}개"), texts


def check_office(path: Path, required: list[str]) -> str:
    main = _MAIN.get(path.suffix.lower())
    if not main:
        raise ValueError("DOCX, PPTX, XLSX 파일만 검사할 수 있습니다.")
    try:
        with ZipFile(path) as archive:
            files = archive.infolist()
            if len(files) > 4096 or sum(f.file_size for f in files) > 256 * 1024 * 1024:
                raise ValueError("문서 크기가 검사 한도를 넘었습니다.")
            if len(files) != len(set(archive.namelist())):
                raise ValueError("문서에 중복된 파일이 있습니다.")
            summary, texts = _contents(archive, main)
    except (OSError, BadZipFile, ET.ParseError, EOFError, RuntimeError,
            zlib.error, LookupError, StopIteration) as exc:
        raise ValueError("Office 파일이 손상되었거나 필수 구성 요소가 없습니다.") from exc
    for term in required:
        if not any(term in text for text in texts):
            raise ValueError(f"필수 문구 누락 · {term}")
    return f"{summary} 검사 통과 · 필수 문구 {len(required)}개 확인"
