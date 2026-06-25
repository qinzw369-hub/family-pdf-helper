import logging
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from converters.conversion_config import get_public_base_url
from converters.docx_to_pdf import LIBREOFFICE_NOT_FOUND, convert_docx_to_pdf
from converters.image_to_pdf import convert_images_to_pdf
from jobs.conversion_worker import run_docx_conversion_job
from jobs.job_store import create_job, get_job
from utils.file_utils import (
    MAX_DOCX_FILE_SIZE,
    MAX_FILE_SIZE,
    MAX_IMAGE_FILE_SIZE,
    cleanup_old_files,
    ensure_dir,
    get_file_size,
    get_supported_image_ext,
    is_supported_docx,
    make_unique_filename,
    resolve_upload_file,
    resolve_output_pdf,
)

BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
OUTPUTS_DIR = BASE_DIR / "outputs"
MAX_IMAGES = 8
LOGGER = logging.getLogger(__name__)

app = FastAPI(title="family-pdf-helper")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UploadedImagesRequest(BaseModel):
    file_ids: list[str]


def prepare_directories():
    ensure_dir(UPLOADS_DIR)
    ensure_dir(OUTPUTS_DIR)
    cleanup_old_files(UPLOADS_DIR)
    cleanup_old_files(OUTPUTS_DIR)


prepare_directories()


@app.get("/health")
def health():
    return {"success": True, "message": "family-pdf-helper server is running"}


async def save_upload(upload_file, target_path, max_size=MAX_FILE_SIZE, too_large_detail="文件大小超过限制。"):
    size = 0
    with open(target_path, "wb") as target:
        while True:
            chunk = await upload_file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > max_size:
                target.close()
                Path(target_path).unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail=too_large_detail)
            target.write(chunk)
    return size


async def save_upload_file(upload_file, target_path, max_size=MAX_FILE_SIZE, too_large_detail="文件大小超过限制。"):
    saved_path = Path(target_path)
    size = await save_upload(upload_file, saved_path, max_size=max_size, too_large_detail=too_large_detail)
    return saved_path, size


def pdf_response(output_path):
    return {
        "success": True,
        "pdf_url": f"/files/{output_path.name}",
        "filename": output_path.name,
        "file_size": get_file_size(output_path),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def public_job_response(job):
    return {
        "success": True,
        "job_id": job["job_id"],
        "status": job["status"],
        "progress": job["progress"],
        "engine": job.get("engine", ""),
        "pdf_url": job.get("pdf_url", ""),
        "filename": job.get("filename", ""),
        "file_size": job.get("file_size", 0),
        "error": job.get("error", ""),
        "warning": job.get("warning", ""),
    }


@app.post("/upload/image")
async def upload_image(file: UploadFile = File(...)):
    cleanup_old_files(UPLOADS_DIR)

    upload_suffix = get_supported_image_ext(file.filename, file.content_type)
    if not upload_suffix:
        raise HTTPException(status_code=400, detail="当前只支持 JPG、PNG、WEBP 图片。")

    upload_name = make_unique_filename(file.filename or "image", upload_suffix)
    upload_path = UPLOADS_DIR / upload_name
    await save_upload(file, upload_path, max_size=MAX_IMAGE_FILE_SIZE, too_large_detail="单张图片不能超过 10MB。")

    return {
        "success": True,
        "file_id": upload_name,
        "filename": upload_name,
    }


@app.post("/convert/images")
async def convert_images(files: list[UploadFile] = File(...)):
    cleanup_old_files(UPLOADS_DIR)
    cleanup_old_files(OUTPUTS_DIR)

    if not files:
        raise HTTPException(status_code=400, detail="请先选择要转换的文件。")
    if len(files) > MAX_IMAGES:
        raise HTTPException(status_code=400, detail="一次最多支持 8 张图片。")

    image_paths = []
    for upload in files:
        upload_suffix = get_supported_image_ext(upload.filename, upload.content_type)
        if not upload_suffix:
            raise HTTPException(status_code=400, detail="当前只支持 JPG、PNG、WEBP 图片。")
        upload_name = make_unique_filename(upload.filename or "image", upload_suffix)
        upload_path = UPLOADS_DIR / upload_name
        await save_upload(upload, upload_path, max_size=MAX_IMAGE_FILE_SIZE, too_large_detail="单张图片不能超过 10MB。")
        image_paths.append(upload_path)

    output_name = make_unique_filename("images.pdf", ".pdf")
    output_path = OUTPUTS_DIR / output_name

    try:
        convert_images_to_pdf(image_paths, output_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return pdf_response(output_path)


@app.post("/convert/uploaded-images")
async def convert_uploaded_images(request: UploadedImagesRequest):
    cleanup_old_files(UPLOADS_DIR)
    cleanup_old_files(OUTPUTS_DIR)

    if not request.file_ids:
        raise HTTPException(status_code=400, detail="请先选择要转换的文件。")
    if len(request.file_ids) > MAX_IMAGES:
        raise HTTPException(status_code=400, detail="一次最多支持 8 张图片。")

    image_paths = []
    for file_id in request.file_ids:
        try:
            image_path = resolve_upload_file(UPLOADS_DIR, file_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="上传文件不存在。") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if not get_supported_image_ext(image_path.name):
            raise HTTPException(status_code=400, detail="当前只支持 JPG、PNG、WEBP 图片。")
        image_paths.append(image_path)

    output_name = make_unique_filename("images.pdf", ".pdf")
    output_path = OUTPUTS_DIR / output_name

    try:
        convert_images_to_pdf(image_paths, output_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return pdf_response(output_path)


@app.post("/convert/docx")
async def convert_docx(file: UploadFile = File(...)):
    cleanup_old_files(UPLOADS_DIR)
    cleanup_old_files(OUTPUTS_DIR)

    if not file:
        raise HTTPException(status_code=400, detail="请先选择要转换的文件。")
    if not is_supported_docx(file.filename):
        raise HTTPException(status_code=400, detail="请上传 .docx 格式文件。")

    upload_name = make_unique_filename(file.filename, ".docx")
    upload_path = UPLOADS_DIR / upload_name
    saved_docx_path, saved_size = await save_upload_file(
        file,
        upload_path,
        max_size=MAX_DOCX_FILE_SIZE,
        too_large_detail="Word 文件不能超过 30MB。",
    )
    LOGGER.info(
        "DOCX upload saved: original_filename=%s saved_docx_path=%s saved_filename=%s exists=%s file_size=%s",
        file.filename,
        saved_docx_path,
        saved_docx_path.name,
        saved_docx_path.exists(),
        saved_size,
    )

    try:
        conversion_result = convert_docx_to_pdf(saved_docx_path, OUTPUTS_DIR)
        converted_path = Path(conversion_result["pdf_path"])
        output_name = make_unique_filename(file.filename, ".pdf")
        output_path = OUTPUTS_DIR / output_name
        converted_path.replace(output_path)
    except RuntimeError as exc:
        detail = str(exc)
        LOGGER.exception("DOCX conversion failed: saved_docx_path=%s detail=%s", saved_docx_path, detail)
        if LIBREOFFICE_NOT_FOUND in detail:
            raise HTTPException(status_code=500, detail=LIBREOFFICE_NOT_FOUND) from exc
        if "OnlyOffice" in detail or "PUBLIC_BASE_URL" in detail:
            raise HTTPException(status_code=500, detail=detail) from exc
        raise HTTPException(status_code=500, detail="Word 转 PDF 失败，请检查文件是否损坏，或稍后再试。") from exc
    except Exception as exc:
        LOGGER.exception("DOCX conversion crashed: saved_docx_path=%s", saved_docx_path)
        raise HTTPException(status_code=500, detail="Word 转 PDF 失败，请检查文件是否损坏，或稍后再试。") from exc

    response = pdf_response(output_path)
    response["engine"] = conversion_result.get("engine", "")
    response["warning"] = conversion_result.get("warning", "")
    return response


@app.post("/convert/docx/start")
async def start_docx_conversion(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    cleanup_old_files(UPLOADS_DIR)
    cleanup_old_files(OUTPUTS_DIR)

    if not file:
        raise HTTPException(status_code=400, detail="请先选择要转换的文件。")
    if not is_supported_docx(file.filename):
        raise HTTPException(status_code=400, detail="请上传 .docx 格式文件。")

    upload_name = make_unique_filename(file.filename, ".docx")
    upload_path = UPLOADS_DIR / upload_name
    saved_docx_path, saved_size = await save_upload_file(
        file,
        upload_path,
        max_size=MAX_DOCX_FILE_SIZE,
        too_large_detail="Word 文件不能超过 30MB。",
    )
    LOGGER.info(
        "DOCX async upload saved: original_filename=%s saved_docx_path=%s saved_filename=%s exists=%s file_size=%s",
        file.filename,
        saved_docx_path,
        saved_docx_path.name,
        saved_docx_path.exists(),
        saved_size,
    )

    job = create_job(saved_docx_path)
    background_tasks.add_task(run_docx_conversion_job, job["job_id"], saved_docx_path, OUTPUTS_DIR, file.filename)
    return {
        "success": True,
        "job_id": job["job_id"],
        "status": "pending",
    }


@app.get("/convert/jobs/{job_id}")
def get_conversion_job(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="转换任务不存在。")
    return public_job_response(job)


@app.get("/internal/uploads/{filename}")
def get_internal_upload_file(filename: str):
    LOGGER.info("Internal upload requested: filename=%s", filename)
    try:
        upload_path = resolve_upload_file(UPLOADS_DIR, filename)
    except FileNotFoundError as exc:
        missing_path = (UPLOADS_DIR / filename).resolve()
        LOGGER.warning(
            "Internal upload missing: requested_filename=%s resolved_file_path=%s exists=%s",
            filename,
            missing_path,
            missing_path.exists(),
        )
        raise HTTPException(status_code=404, detail="上传文件不存在。") from exc
    except ValueError as exc:
        LOGGER.warning("Internal upload unsafe filename: requested_filename=%s error=%s", filename, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if upload_path.suffix.lower() != ".docx":
        LOGGER.warning(
            "Internal upload rejected non-docx: requested_filename=%s resolved_file_path=%s exists=%s file_size=%s",
            filename,
            upload_path,
            upload_path.exists(),
            get_file_size(upload_path) if upload_path.exists() else 0,
        )
        raise HTTPException(status_code=400, detail="只允许读取 DOCX 文件。")

    LOGGER.info(
        "Internal upload resolved: requested_filename=%s resolved_file_path=%s exists=%s file_size=%s",
        filename,
        upload_path,
        upload_path.exists(),
        get_file_size(upload_path),
    )
    return FileResponse(
        upload_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=upload_path.name,
    )


@app.get("/debug/public-url/{filename}")
def debug_public_url(filename: str):
    LOGGER.info("Debug public URL requested: filename=%s", filename)
    try:
        upload_path = resolve_upload_file(UPLOADS_DIR, filename)
    except FileNotFoundError as exc:
        missing_path = (UPLOADS_DIR / filename).resolve()
        LOGGER.warning(
            "Debug public URL missing upload: requested_filename=%s resolved_file_path=%s exists=%s",
            filename,
            missing_path,
            missing_path.exists(),
        )
        raise HTTPException(status_code=404, detail="上传文件不存在。") from exc
    except ValueError as exc:
        LOGGER.warning("Debug public URL unsafe filename: requested_filename=%s error=%s", filename, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    public_base_url = get_public_base_url()
    if not public_base_url:
        raise HTTPException(status_code=500, detail="PUBLIC_BASE_URL 未配置。")

    public_url = f"{public_base_url}/internal/uploads/{quote(upload_path.name)}"
    LOGGER.info(
        "Debug public URL resolved: requested_filename=%s resolved_file_path=%s exists=%s file_size=%s public_url=%s",
        filename,
        upload_path,
        upload_path.exists(),
        get_file_size(upload_path),
        public_url,
    )
    return {
        "success": True,
        "filename": upload_path.name,
        "public_url": public_url,
        "exists": upload_path.exists(),
        "file_size": get_file_size(upload_path),
    }


@app.get("/files/{filename}")
def get_pdf_file(filename: str):
    try:
        pdf_path = resolve_output_pdf(OUTPUTS_DIR, filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="文件不存在。") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=pdf_path.name,
    )
