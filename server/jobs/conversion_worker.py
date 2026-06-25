import logging
from pathlib import Path

from converters.docx_to_pdf import convert_docx_to_pdf
from jobs.job_store import update_job
from utils.file_utils import get_file_size, make_unique_filename


LOGGER = logging.getLogger(__name__)
NORMAL_CONVERT_WARNING = "已使用普通转换，复杂排版可能存在差异"


def run_docx_conversion_job(job_id, source_path, output_dir, original_filename):
    source = Path(source_path)
    out_dir = Path(output_dir)
    update_job(job_id, status="running", progress=10)
    LOGGER.info("DOCX job started: job_id=%s source_path=%s output_dir=%s", job_id, source, out_dir)

    try:
        result = convert_docx_to_pdf(source, out_dir)
        converted_path = Path(result["pdf_path"])
        output_name = make_unique_filename(original_filename or source.name, ".pdf")
        output_path = out_dir / output_name
        converted_path.replace(output_path)

        engine = result.get("engine", "")
        warning = result.get("warning", "")
        if engine == "libreoffice" and not warning:
            warning = NORMAL_CONVERT_WARNING

        update_job(
            job_id,
            status="success",
            progress=100,
            output_path=str(output_path),
            engine=engine,
            pdf_url=f"/files/{output_path.name}",
            filename=output_path.name,
            file_size=get_file_size(output_path),
            warning=warning,
            error="",
        )
        LOGGER.info(
            "DOCX job finished: job_id=%s engine=%s output_path=%s file_size=%s warning=%s",
            job_id,
            engine,
            output_path,
            get_file_size(output_path),
            warning,
        )
    except Exception as exc:
        LOGGER.exception("DOCX job failed: job_id=%s source_path=%s", job_id, source)
        update_job(
            job_id,
            status="failed",
            progress=100,
            error=str(exc) or "Word 转 PDF 失败，请稍后再试。",
        )

