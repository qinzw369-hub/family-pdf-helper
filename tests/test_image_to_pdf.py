import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server.converters.image_to_pdf import convert_images_to_pdf


def test_convert_images_to_pdf_creates_non_empty_pdf(tmp_path):
    first = tmp_path / "first.png"
    second = tmp_path / "second.webp"
    output = tmp_path / "merged.pdf"

    Image.new("RGBA", (80, 80), (255, 0, 0, 128)).save(first)
    Image.new("RGB", (80, 80), (0, 128, 255)).save(second)

    convert_images_to_pdf([first, second], output)

    assert output.exists()
    assert output.stat().st_size > 0
