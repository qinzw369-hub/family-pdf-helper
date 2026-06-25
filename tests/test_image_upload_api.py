import sys
import asyncio
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import BackgroundTasks, HTTPException
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVER_ROOT = PROJECT_ROOT / "server"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(SERVER_ROOT))

import main


class FakeUploadFile:
    def __init__(self, filename, content_type, data):
        self.filename = filename
        self.content_type = content_type
        self._data = data
        self._sent = False

    async def read(self, size=-1):
        if self._sent:
            return b""
        self._sent = True
        return self._data


def make_image_bytes(color):
    data = BytesIO()
    Image.new("RGB", (80, 80), color).save(data, format="JPEG")
    return data.getvalue()


def test_upload_images_one_by_one_then_merge_pdf(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    monkeypatch.setattr(main, "UPLOADS_DIR", uploads)
    monkeypatch.setattr(main, "OUTPUTS_DIR", outputs)
    main.prepare_directories()

    first_data = asyncio.run(
        main.upload_image(
            FakeUploadFile("wx-temp-file", "image/jpeg", make_image_bytes((255, 0, 0)))
        )
    )
    second_data = asyncio.run(
        main.upload_image(
            FakeUploadFile("wx-temp-file", "image/jpeg", make_image_bytes((0, 128, 255)))
        )
    )

    assert first_data["success"] is True
    assert second_data["success"] is True
    assert first_data["file_id"].endswith(".jpg")
    assert second_data["file_id"].endswith(".jpg")

    data = asyncio.run(
        main.convert_uploaded_images(
            main.UploadedImagesRequest(file_ids=[first_data["file_id"], second_data["file_id"]])
        )
    )

    assert data["success"] is True
    assert data["pdf_url"].startswith("/files/")
    assert data["filename"].endswith(".pdf")
    assert data["file_size"] > 0
    assert (outputs / data["filename"]).exists()


def test_convert_images_rejects_more_than_eight_files(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    monkeypatch.setattr(main, "UPLOADS_DIR", uploads)
    monkeypatch.setattr(main, "OUTPUTS_DIR", outputs)
    main.prepare_directories()

    files = [
        FakeUploadFile(f"image_{index}.jpg", "image/jpeg", make_image_bytes((index, 0, 0)))
        for index in range(9)
    ]

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main.convert_images(files))

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "一次最多支持 8 张图片。"


def test_convert_uploaded_images_rejects_more_than_eight_file_ids(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    monkeypatch.setattr(main, "UPLOADS_DIR", uploads)
    monkeypatch.setattr(main, "OUTPUTS_DIR", outputs)
    main.prepare_directories()

    request = main.UploadedImagesRequest(file_ids=[f"image_{index}.jpg" for index in range(9)])

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main.convert_uploaded_images(request))

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "一次最多支持 8 张图片。"


def test_upload_image_rejects_single_image_over_10mb(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    monkeypatch.setattr(main, "UPLOADS_DIR", uploads)
    main.prepare_directories()

    oversized = b"x" * (10 * 1024 * 1024 + 1)

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main.upload_image(FakeUploadFile("large.jpg", "image/jpeg", oversized)))

    assert exc_info.value.status_code == 413
    assert exc_info.value.detail == "单张图片不能超过 10MB。"


def test_start_docx_conversion_rejects_word_over_30mb(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    monkeypatch.setattr(main, "UPLOADS_DIR", uploads)
    monkeypatch.setattr(main, "OUTPUTS_DIR", outputs)
    main.prepare_directories()

    oversized = b"x" * (30 * 1024 * 1024 + 1)

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            main.start_docx_conversion(
                BackgroundTasks(),
                FakeUploadFile("large.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", oversized),
            )
        )

    assert exc_info.value.status_code == 413
    assert exc_info.value.detail == "Word 文件不能超过 30MB。"
