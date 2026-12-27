"""Synthetic, in-memory image fixtures only."""

import base64
import unittest
from io import BytesIO
from unittest.mock import patch

import vision_input
from PIL import Image

VISION = {"vision": True}


def encode(image, fmt, **kwargs):
    data = BytesIO()
    image.save(data, format=fmt, **kwargs)
    return base64.b64encode(data.getvalue()).decode("ascii")


def converted(encoded):
    text = vision_input.prepare(encoded, VISION)
    return Image.open(BytesIO(base64.b64decode(text, validate=True)))


class VisionInputTests(unittest.TestCase):
    def test_formats_and_small_dimensions(self):
        for fmt in ("JPEG", "PNG", "WEBP"):
            image = Image.new("RGB", (64, 32), "blue")
            with self.subTest(fmt=fmt), converted(encode(image, fmt)) as output:
                self.assertEqual((output.format, output.mode, output.size), ("JPEG", "RGB", image.size))

    def test_rotation_resize_and_metadata(self):
        image = Image.new("RGB", (1800, 900), "green")
        exif = Image.Exif()
        exif[274] = 6  # Rotate 90 degrees clockwise.
        exif[270] = "not-for-export"
        with converted(encode(image, "JPEG", exif=exif, icc_profile=b"not-for-export")) as output:
            self.assertEqual(output.size, (720, 1440))
            self.assertFalse(output.getexif())
            self.assertNotIn("icc_profile", output.info)

    def test_transparency_on_white(self):
        image = Image.new("RGBA", (96, 32), (255, 0, 0, 0))
        image.paste((0, 0, 0, 128), (32, 0, 64, 32))
        image.paste((0, 0, 0, 255), (64, 0, 96, 32))
        with converted(encode(image, "PNG")) as output:
            for x, channel in [(16, 255), (48, 127), (80, 0)]:
                self.assertEqual(output.getpixel((x, 16)), (channel,) * 3)

    def test_unavailable_model_wrong_format_and_data_uri(self):
        image = Image.new("RGB", (8, 8), "red")
        good = encode(image, "PNG")
        for model in ({}, {"vision": False}, {"vision": "yes"}):
            with self.subTest(model=model), self.assertRaisesRegex(ValueError, "모델"):
                vision_input.prepare(good, model)
        for raw in ("", "%%%", "한글", "Zm9v", "data:image/png;base64," + good, encode(image, "GIF")):
            with self.subTest(raw=raw[:12]), self.assertRaises(ValueError):
                vision_input.prepare(raw, VISION)

    def test_rejects_animation(self):
        frames = [Image.new("RGB", (10, 10), color) for color in ("blue", "red")]
        for fmt in ("PNG", "WEBP"):
            raw = encode(frames[0], fmt, save_all=True, append_images=frames[1:], duration=100)
            with self.subTest(fmt=fmt), self.assertRaises(ValueError):
                vision_input.prepare(raw, VISION)

    def test_size_and_pixel_limits(self):
        with patch.object(vision_input.base64, "b64decode") as decode, self.assertRaises(ValueError):
            vision_input.prepare("a" * (8 * 1024 * 1024 + 1), VISION)
        decode.assert_not_called()
        with patch.object(vision_input, "_MAX_PIXELS", 63), self.assertRaisesRegex(ValueError, "화소"):
            vision_input.prepare(encode(Image.new("RGB", (8, 8)), "PNG"), VISION)


if __name__ == "__main__":
    unittest.main()
