"""Offline checks with synthetic Hangul records and no personal files."""

import gzip
import struct
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import hangul


def _record(tag, level, value):
    return struct.pack("<I", tag | level << 10 | len(value) << 20) + value


def _form(label="이름", count=2):
    def cell(row):
        return _record(72, 2, struct.pack("<IIHHHH", 1, 0, 0, row, 1, 1) + bytes(31))

    def paragraph(text):
        value = (text + "\r").encode("utf-16-le")
        header = bytearray(24)
        struct.pack_into("<I", header, 0, 0x80000000 | len(value) // 2)
        struct.pack_into("<HHH", header, 12, 1, 0, 1)
        line = bytearray(36)
        struct.pack_into("<I", line, 12, 1000)
        struct.pack_into("<I", line, 28, 5000)
        return (_record(66, 2, bytes(header)) + (_record(67, 3, value) if text else b"")
                + _record(68, 3, bytes(8)) + _record(69, 3, bytes(line)))

    return (_record(77, 2, struct.pack("<IHH", 0, count, 1)) + cell(0) + paragraph(label)
            + cell(1) + paragraph("") + _record(66, 0, bytes(24)))


class HangulTests(unittest.TestCase):
    def test_insertion_and_refusal_to_replace(self):
        data = _form()
        before = list(hangul._records(data))
        result = hangul._insert(data, "테스트")
        after = list(hangul._records(result))
        self.assertEqual(len(after), len(before) + 1)
        text = [(tag, hangul._text(s)) for tag, _, _, s in after if tag == 67]
        self.assertEqual(text, [(67, "이름"), (67, "테스트")])
        self.assertEqual(struct.unpack_from("<I", after[7][3])[0], 0x80000004)
        self.assertEqual(after[7][3][4:], before[7][3][4:])
        self.assertEqual([r[3] for r in before[8:]], [r[3] for r in after[9:]])
        for bad in (result, data + data, _form(label="기타"), _form(count=3), data[:-3]):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                hangul._insert(bad, "가나다")

    def test_gzip_footer_and_exact_stream_length(self):
        data = _form() * 8
        for footer in (False, True):
            marker = hangul._footer(data) if footer else b""
            size = len(zlib.compress(data, 1)[2:-4]) + len(marker) + 10
            packed = hangul._pack(data, size, footer)
            self.assertEqual(len(packed), size)
            self.assertEqual(hangul._unpack(packed), (data, footer))
            if footer:
                self.assertEqual(gzip.decompress(bytes.fromhex("1f8b0800000000000003") + packed), data)
            with self.assertRaises(ValueError):
                hangul._unpack(packed + b"bad")
        with self.assertRaises(ValueError):
            hangul._pack(data, 1, True)

    def test_hwp_read_only_if_no_olefile(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.hwp"
            path.write_bytes(b"fake")
            output = Path(tmp) / "copy.hwp"
            with patch.object(hangul, "import_module", side_effect=ImportError):
                with self.assertRaisesRegex(ValueError, "olefile"):
                    hangul.inspect_document(path)
                with self.assertRaisesRegex(ValueError, "olefile"):
                    hangul.fill_name(path, "가나다", output)
            self.assertFalse(output.exists())
            with self.assertRaises(FileExistsError):
                hangul.fill_name(path, "가나다", path)
            with self.assertRaises(ValueError):
                hangul.fill_name(path, "가나다\n", output)
            self.assertEqual(path.read_bytes(), b"fake")

    def test_hwpx_extract_in_document_order_no_external_entity(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "form.hwpx"
            with ZipFile(path, "w") as archive:
                for i in (10, 1, 3):
                    doc = f'<hp:sec xmlns:hp="urn:example"><hp:t>내용 {i}</hp:t></hp:sec>'
                    archive.writestr(f"Contents/section{i}.xml", doc)
                archive.writestr("Contents/header.xml", "<t>제외</t>")
                archive.writestr("Contents/section11.xml", '<!DOCTYPE r [<!ENTITY t "skip">]><r><t>&t;</t></r>')
            self.assertEqual(hangul.inspect_document(path), "내용 1\n내용 3\n내용 10")
            with self.assertRaises(ValueError):
                hangul.fill_name(path, "가나다", Path(tmp) / "out.hwpx")


if __name__ == "__main__":
    unittest.main()
