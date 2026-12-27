"""Offline checks for the locally generated phone pairing symbol."""

import base64
import hashlib
import struct
import unittest
import zlib

from pair_qr import data_uri

SAMPLE = "https://192.168.222.111:8766/#pair=abcdefghijks"


class PairQrTest(unittest.TestCase):
    def pixels(self, text):
        prefix, payload = data_uri(text).split(",", 1)
        self.assertEqual(prefix, "data:image/png;base64")
        raw = base64.b64decode(payload, validate=True)
        self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
        offset, chunks = 8, {}
        while offset < len(raw):
            size, tag = struct.unpack_from(">I4s", raw, offset)
            end = offset + 8 + size
            chunks[tag] = raw[offset + 8 : end]
            self.assertEqual(struct.unpack_from(">I", raw, end)[0], zlib.crc32(tag + chunks[tag]))
            offset = end + 4
        self.assertEqual(list(chunks), [b"IHDR", b"IDAT", b"IEND"])
        self.assertEqual(struct.unpack(">IIBBBBB", chunks[b"IHDR"]), (328, 328, 8, 0, 0, 0, 0))
        data = zlib.decompress(chunks[b"IDAT"])
        self.assertEqual(len(data), 329 * 328)
        self.assertEqual(data[::329], bytes(328))
        return [data[n + 1 : n + 329] for n in range(0, len(data), 329)]

    def test_verified_reference(self):
        # Raw pixels, not the compressor's platform-dependent representation.
        # ZXing independently decoded this sample as version 4, ECC M, mask 0.
        rows = self.pixels(SAMPLE)
        self.assertEqual(
            hashlib.sha256(b"".join(rows)).hexdigest(),
            "236cbc4521d04e5bc65beb7ed18bb4134e2fb8224f3ed148c22c5c92e719875d",
        )

    def test_minimum_and_maximum_with_quiet_zone(self):
        for length in (1, 56, 62):
            with self.subTest(length=length):
                rows = self.pixels("X" * length)
                self.assertEqual(set(b"".join(rows)), {0, 255})
                self.assertEqual(rows[:32] + rows[-32:], [b"\xff" * 328] * 64)
                for row in rows:
                    self.assertEqual(row[:32] + row[-32:], b"\xff" * 64)
                self.assertEqual(rows[32][32:88], bytes(56))

    def test_invalid_without_echoing_link(self):
        for text in ("", "가", "name\n", "X" * 63, "0\x7f"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "ASCII"):
                data_uri(text)


if __name__ == "__main__":
    unittest.main()
