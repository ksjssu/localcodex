"""Read Hangul text and fill a narrowly defined HWP 5 table in a new file.

Hancom HWP 5.0 revision 1.3, tables 58, 60, 65 and 79–80. A preview
stream is not the document body and is deliberately never edited.
"""

import re
import struct
import zlib
from importlib import import_module
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

MAX_BYTES = 8 * 1024 * 1024
BODY = "BodyText/Section0"


def _read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("한글 문서는 8MiB 이하의 일반 파일을 지정하세요.")
    return path.read_bytes()


def _open(data, *, write=False):
    try:
        module = import_module("olefile")
    except ImportError as exc:
        raise ValueError("이 환경에서 HWP 5를 읽으려면 olefile이 필요합니다.") from exc
    return module.OleFileIO(data, write_mode=write, raise_defects=module.DEFECT_INCORRECT)


def _flags(doc):
    header = doc.openstream("FileHeader").read()
    if len(header) != 256 or not header.startswith(b"HWP Document File\0") or header[35] != 5:
        raise ValueError("한글 5.x 파일이 아닙니다.")
    flags, = struct.unpack_from("<I", header, 36)
    if flags & 0x16:
        raise ValueError("암호 또는 배포 제한이 설정된 한글 파일입니다.")
    return flags


def _footer(data):
    return struct.pack("<II", zlib.crc32(data), len(data))


def _unpack(blob):
    codec = zlib.decompressobj(-15)
    data = codec.decompress(blob, MAX_BYTES + 1)
    if (len(data) > MAX_BYTES or not codec.eof or codec.unused_data not in (b"", _footer(data))):
        raise ValueError("HWP 본문 크기 또는 무결성을 확인할 수 없습니다.")
    return data, bool(codec.unused_data)


def _records(data):
    i = 0
    while i < len(data):
        if len(data) - i < 4:
            raise ValueError("HWP 레코드 헤더가 잘렸습니다.")
        header, = struct.unpack_from("<I", data, i)
        i += 4
        size = header >> 20
        if size == 4095:
            if len(data) - i < 4:
                raise ValueError("HWP 확장 레코드 길이가 없습니다.")
            size, = struct.unpack_from("<I", data, i)
            i += 4
        if i + size > len(data):
            raise ValueError("HWP 레코드 길이가 잘못되었습니다.")
        yield header & 1023, header >> 10 & 1023, i, data[i:i + size]
        i += size


def _text(raw):
    # Inline and extended controls use eight UTF-16 units including their marker.
    result = bytearray()
    i = 0
    while i + 1 < len(raw):
        code = int.from_bytes(raw[i:i + 2], "little")
        if code in {1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, *range(14, 24)}:
            i += 16
            continue
        if code >= 32 or code in (10, 13):
            result.extend(raw[i:i + 2])
        i += 2
    return result.decode("utf-16-le").strip()


def inspect_document(path: Path) -> str:
    """Return body text only. No previews, scripts or embedded files are executed."""
    blob = _read(path)
    parts = []
    if path.suffix.lower() == ".hwpx":
        etree = import_module("lxml.etree")

        with ZipFile(BytesIO(blob)) as archive:
            sections = [f for f in archive.infolist() if re.fullmatch(r"Contents/section\d+\.xml", f.filename)]
            if not sections or sum(f.file_size for f in sections) > MAX_BYTES:
                raise ValueError("HWPX 본문을 확인할 수 없습니다.")
            for part in sorted(sections, key=lambda f: int(f.filename[16:-4])):
                parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
                root = etree.fromstring(archive.read(part), parser)
                parts.extend(t.text for t in root.iter("{*}t") if t.text)
    elif path.suffix.lower() == ".hwp":
        with _open(BytesIO(blob)) as doc:
            flags = _flags(doc)
            sections = [int(p[1][7:]) for p in doc.listdir()
                        if len(p) == 2 and p[0] == "BodyText" and re.fullmatch(r"Section\d+", p[1])]
            total = 0
            for idx in sorted(sections):
                raw = doc.openstream(f"BodyText/Section{idx}").read()
                data = _unpack(raw)[0] if flags & 1 else raw
                total += len(data)
                if total > MAX_BYTES:
                    raise ValueError("HWP 본문 크기 제한을 초과했습니다.")
                parts.extend(_text(text) for tag, _, _, text in _records(data) if tag == 67)
    else:
        raise ValueError("HWP 5 또는 HWPX 파일을 지정하세요.")
    return "\n".join(t for t in parts if t)


def _insert(data, name):
    # Accept only a simple one-paragraph name column with exactly one row below.
    if len(data) > 131072:
        raise ValueError("편집 가능한 양식의 크기를 초과했습니다.")
    rows = list(_records(data))
    labels = [i for i, (tag, _, _, raw) in enumerate(rows) if tag == 67 and _text(raw) == "이름"]
    if len(labels) != 1 or labels[0] < 2:
        raise ValueError("유일한 이름 열을 확인하지 못했습니다.")
    pos = labels[0] - 2
    if [r[:2] for r in rows[pos:pos + 3]] != [(72, 2), (66, 2), (67, 3)]:
        raise ValueError("지원하는 표 머리글 구조가 아닙니다.")
    table = next((i for i in range(pos - 1, -1, -1) if rows[i][1] <= 1 or rows[i][0] == 77), None)
    if table is None or rows[table][:2] != (77, 2) or len(rows[table][3]) < 8:
        raise ValueError("이름 열이 속한 표를 확인하지 못했습니다.")
    count, columns = struct.unpack_from("<HH", rows[table][3], 4)
    end = next((i for i in range(table + 1, len(rows)) if rows[i][1] < 2), len(rows))
    cells = [i for i in range(table + 1, end) if rows[i][:2] == (72, 2)]
    if any(len(rows[i][3]) < 34 for i in cells):
        raise ValueError("잘못된 셀 헤더입니다.")
    col, row, w, h = struct.unpack_from("<4H", rows[pos][3], 8)
    if (w, h) != (1, 1) or row + 2 != count or col >= columns:
        raise ValueError("이름 열 아래에 한 행만 있는 양식을 지원합니다.")
    targets = [i for i in cells if struct.unpack_from("<4H", rows[i][3], 8) == (col, row + 1, 1, 1)]
    if len(targets) != 1:
        raise ValueError("이름 입력 셀이 모호합니다.")
    index, = targets
    stop = next((i for i in cells if i > index), end)
    if [r[:2] for r in rows[index:stop]] != [(72, 2), (66, 2), (68, 3), (69, 3)]:
        raise ValueError("이름 칸이 비어 있지 않거나 복잡한 셀입니다.")
    cell, para, style, line = (r[3] for r in rows[index:stop])
    if (cell[:4] != b"\x01\0\0\0" or len(para) != 24 or para[:8] != b"\x01\0\0\x80\0\0\0\0"
            or struct.unpack_from("<HHH", para, 12) != (1, 0, 1) or len(style) != 8 or len(line) != 36
            or struct.unpack_from("<I", line, 28)[0] < len(name) * struct.unpack_from("<I", line, 12)[0]):
        raise ValueError("기본 한 줄 셀에 이름을 넣을 공간이 없습니다.")
    start = rows[index + 1][2]
    text = (name + "\r").encode("utf-16-le")
    record = struct.pack("<I", len(text) << 20 | 3 << 10 | 67) + text
    return data[:start] + struct.pack("<I", 0x80000000 | len(text) // 2) + para[4:] + record + data[start + len(para):]


def _pack(data, length, footer):
    # olefile requires an exact stream length. Use only complete valid DEFLATE
    # blocks and an updated CRC/length when the original stream had that footer.
    tail = _footer(data) if footer else b""
    for level in (1, 2, 3, 6, 9):
        for split in range(0, len(data), max(1, len(data) // 128)):
            codec = zlib.compressobj(level, zlib.DEFLATED, -15)
            head = codec.compress(data[:split]) + codec.flush(zlib.Z_FULL_FLUSH)
            rest = codec.compress(data[split:]) + codec.flush() + tail
            gap = length - len(head) - len(rest)
            if 0 <= gap <= 20 and gap % 5 == 0:
                return head + b"\0\0\0\xff\xff" * (gap // 5) + rest
    raise ValueError("원본 스트림과 같은 크기로 안전하게 저장할 수 없습니다.")


def fill_name(path: Path, name: str, output: Path) -> dict:
    """Write a separate HWP 5 copy with one name inserted. Never overwrite files."""
    if path.suffix.lower() != ".hwp" or output.suffix.lower() != ".hwp" or not re.fullmatch("[가-힣]{2,4}", name):
        raise ValueError("HWP 5 파일과 한글 2~4자 이름이 필요합니다.")
    if output.exists() or output.is_symlink():
        raise FileExistsError("출력 파일이 이미 있습니다.")
    original = _read(path)
    stream = BytesIO(original)
    with _open(stream, write=True) as doc:
        if _flags(doc) != 1 or [p for p in doc.listdir() if p[0] == "BodyText"] != [["BodyText", "Section0"]]:
            raise ValueError("일반 압축 방식의 단일 구역 한글 5 양식만 지원합니다.")
        body = doc.openstream(BODY).read()
        data, footer = _unpack(body)
        modified = _insert(data, name)
        doc.write_stream(BODY, _pack(modified, len(body), footer))
    result = stream.getvalue()
    with _open(BytesIO(original)) as a, _open(BytesIO(result)) as b:
        if a.listdir() != b.listdir() or _unpack(b.openstream(BODY).read()) != (modified, footer):
            raise ValueError("저장 결과 본문 검증에 실패했습니다.")
        for part in a.listdir():
            if "/".join(part) != BODY and a.openstream(part).read() != b.openstream(part).read():
                raise ValueError("본문 외 데이터가 변경되었습니다.")
    if not any(tag == 67 and _text(raw) == name for tag, _, _, raw in _records(modified)):
        raise ValueError("이름 입력 검증에 실패했습니다.")
    with output.open("xb") as target:
        target.write(result)
    return {"status": "added", "output": str(output), "name": name,
            "note": "이름 칸 본문을 검증했습니다. 미리보기는 원본과 같으며 한컴 화면 확인은 필요합니다."}
