"""Prepare a single local vision attachment without retaining the upload."""

import base64
from io import BytesIO

from PIL import Image, ImageOps

_MAX_BYTES = 6 * 1024 * 1024
_MAX_PIXELS = 20_000_000
_FORMATS = ("JPEG", "PNG", "WEBP")


def prepare(value: str, model: dict) -> str:
    """Convert raw base64 to an oriented, bounded, metadata-free JPEG for Ollama."""
    if not isinstance(model, dict) or model.get("vision") is not True:
        raise ValueError("이미지를 지원하는 로컬 모델을 선택하세요.")
    if not isinstance(value, str) or not 0 < len(value) <= 4 * ((_MAX_BYTES + 2) // 3):
        raise ValueError("6MiB 이하의 이미지 한 장을 첨부하세요.")
    try:
        raw = base64.b64decode(value, validate=True)
    except ValueError as exc:
        raise ValueError("이미지 인코딩이 잘못되었습니다.") from exc
    if len(raw) > _MAX_BYTES:
        raise ValueError("이미지 파일이 6MiB를 넘습니다.")
    try:
        with Image.open(BytesIO(raw), formats=_FORMATS) as src:
            if src.format not in _FORMATS or getattr(src, "n_frames", 1) != 1:
                raise ValueError("움직이지 않는 JPEG, PNG, WebP 한 장만 지원합니다.")
            if src.width * src.height > _MAX_PIXELS:
                raise ValueError("이미지는 최대 2,000만 화소까지 지원합니다.")
            src.thumbnail((1440, 1440), Image.Resampling.LANCZOS)
            rgba = ImageOps.exif_transpose(src).convert("RGBA")
    except (Image.DecompressionBombError, OSError, SyntaxError, OverflowError) as exc:
        raise ValueError("이미지를 읽을 수 없습니다. JPEG, PNG, WebP 파일을 확인하세요.") from exc

    # A fresh canvas drops source metadata, including EXIF location and embedded thumbnails.
    flat = Image.new("RGB", rgba.size, "white")
    flat.paste(rgba, mask=rgba.getchannel("A"))
    output = BytesIO()
    flat.save(output, format="JPEG", quality=90, subsampling=0)
    return base64.b64encode(output.getvalue()).decode("ascii")
