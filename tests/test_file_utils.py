import sys
import time
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server.utils.file_utils import (
    cleanup_old_files,
    ensure_dir,
    get_file_ext,
    get_supported_image_ext,
    is_supported_docx,
    is_supported_image,
    make_unique_filename,
    resolve_upload_file,
    safe_filename,
    validate_uploaded_file_id,
)


def test_ensure_dir_creates_missing_directory(tmp_path):
    target = tmp_path / "nested" / "folder"

    ensure_dir(target)

    assert target.exists()
    assert target.is_dir()


def test_safe_filename_removes_path_and_dangerous_chars():
    assert safe_filename("../my bad:file?.docx") == "my_bad_file_.docx"
    assert safe_filename("") == "file"


def test_get_file_ext_returns_lowercase_extension():
    assert get_file_ext("Family.Photo.JPG") == ".jpg"
    assert get_file_ext("no_extension") == ""


def test_supported_image_extensions():
    assert is_supported_image("photo.jpg")
    assert is_supported_image("photo.jpeg")
    assert is_supported_image("photo.png")
    assert is_supported_image("photo.webp")
    assert not is_supported_image("photo.gif")


def test_supported_image_extension_can_fall_back_to_content_type():
    assert get_supported_image_ext("wx-temp-file", "image/jpeg") == ".jpg"
    assert get_supported_image_ext("wx-temp-file", "image/png") == ".png"
    assert get_supported_image_ext("wx-temp-file", "image/webp") == ".webp"
    assert get_supported_image_ext("photo.jpeg", "application/octet-stream") == ".jpeg"
    assert get_supported_image_ext("wx-temp-file", "image/gif") is None


def test_validate_uploaded_file_id_rejects_unsafe_values():
    assert validate_uploaded_file_id("safe_name.jpg") == "safe_name.jpg"

    for unsafe in ("../evil.jpg", "/tmp/a.jpg", "a/b.jpg", r"a\b.jpg", ""):
        try:
            validate_uploaded_file_id(unsafe)
        except ValueError:
            pass
        else:
            raise AssertionError(f"unsafe file_id was accepted: {unsafe}")


def test_resolve_upload_file_stays_inside_upload_dir(tmp_path):
    upload = tmp_path / "uploads"
    ensure_dir(upload)
    image = upload / "one.jpg"
    image.write_bytes(b"fake")

    assert resolve_upload_file(upload, "one.jpg") == image.resolve()

    for unsafe in ("../one.jpg", "missing.jpg"):
        try:
            resolve_upload_file(upload, unsafe)
        except (FileNotFoundError, ValueError):
            pass
        else:
            raise AssertionError(f"unsafe or missing file_id was accepted: {unsafe}")


def test_supported_docx_extension():
    assert is_supported_docx("letter.docx")
    assert is_supported_docx("LETTER.DOCX")
    assert not is_supported_docx("letter.doc")


def test_make_unique_filename_keeps_suffix_and_extension():
    filename = make_unique_filename("family document.docx", ".pdf")

    assert filename.endswith(".pdf")
    assert "family_document" in filename
    assert len(Path(filename).stem) > len("family_document")


def test_cleanup_old_files_removes_expired_uploads_and_outputs(tmp_path):
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    ensure_dir(uploads)
    ensure_dir(outputs)

    old_upload = uploads / "old.docx"
    old_output = outputs / "old.pdf"
    old_upload.write_bytes(b"old")
    old_output.write_bytes(b"old")

    old_timestamp = time.time() - 25 * 3600
    for path in (old_upload, old_output):
        os.utime(path, (old_timestamp, old_timestamp))

    assert cleanup_old_files(uploads, hours=24) == 1
    assert cleanup_old_files(outputs, hours=24) == 1
    assert not old_upload.exists()
    assert not old_output.exists()


def test_cleanup_old_files_keeps_unexpired_uploads_and_outputs(tmp_path):
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    ensure_dir(uploads)
    ensure_dir(outputs)

    new_upload = uploads / "new.docx"
    new_output = outputs / "new.pdf"
    new_upload.write_bytes(b"new")
    new_output.write_bytes(b"new")

    assert cleanup_old_files(uploads, hours=24) == 0
    assert cleanup_old_files(outputs, hours=24) == 0
    assert new_upload.exists()
    assert new_output.exists()
