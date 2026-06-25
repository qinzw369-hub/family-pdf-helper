import re
import time
import uuid
from pathlib import Path

MAX_IMAGE_FILE_SIZE = 10 * 1024 * 1024
MAX_DOCX_FILE_SIZE = 30 * 1024 * 1024
MAX_FILE_SIZE = MAX_DOCX_FILE_SIZE
SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
SUPPORTED_DOCX_EXTENSIONS = {".docx"}
IMAGE_CONTENT_TYPE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)


def safe_filename(filename):
    name = Path(filename or "file").name
    if not name:
        return "file"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return cleaned or "file"


def get_file_ext(filename):
    return Path(filename or "").suffix.lower()


def is_supported_image(filename):
    return get_file_ext(filename) in SUPPORTED_IMAGE_EXTENSIONS


def get_supported_image_ext(filename, content_type=None):
    ext = get_file_ext(filename)
    if ext in SUPPORTED_IMAGE_EXTENSIONS:
        return ext
    return IMAGE_CONTENT_TYPE_EXTENSIONS.get((content_type or "").lower())


def is_supported_docx(filename):
    return get_file_ext(filename) in SUPPORTED_DOCX_EXTENSIONS


def get_file_size(path):
    return Path(path).stat().st_size


def make_unique_filename(original_filename, suffix):
    safe_name = safe_filename(original_filename)
    stem = Path(safe_name).stem or "file"
    clean_suffix = suffix if suffix.startswith(".") else f".{suffix}"
    return f"{stem}_{uuid.uuid4().hex[:12]}{clean_suffix.lower()}"


def cleanup_old_files(directory, hours=24):
    root = Path(directory)
    if not root.exists():
        return 0

    cutoff = time.time() - hours * 3600
    removed = 0
    for path in root.iterdir():
        if path.is_file() and path.stat().st_mtime < cutoff:
            path.unlink(missing_ok=True)
            removed += 1
    return removed


def resolve_output_pdf(outputs_dir, filename):
    safe_name = safe_filename(filename)
    if get_file_ext(safe_name) != ".pdf":
        raise ValueError("只能下载 PDF 文件。")

    root = Path(outputs_dir).resolve()
    target = (root / safe_name).resolve()
    if root not in target.parents and target != root:
        raise ValueError("文件路径不安全。")
    if not target.exists() or not target.is_file():
        raise FileNotFoundError("文件不存在。")
    return target


def validate_uploaded_file_id(file_id):
    if not file_id:
        raise ValueError("文件 ID 不能为空。")
    if Path(file_id).is_absolute():
        raise ValueError("文件 ID 不安全。")
    if ".." in file_id or "/" in file_id or "\\" in file_id:
        raise ValueError("文件 ID 不安全。")
    if Path(file_id).name != file_id:
        raise ValueError("文件 ID 不安全。")
    return file_id


def resolve_upload_file(upload_dir, file_id):
    safe_id = validate_uploaded_file_id(file_id)
    root = Path(upload_dir).resolve()
    target = (root / safe_id).resolve()
    if root not in target.parents and target != root:
        raise ValueError("文件路径不安全。")
    if not target.exists() or not target.is_file():
        raise FileNotFoundError("上传文件不存在。")
    return target
