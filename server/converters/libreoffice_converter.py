import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

LIBREOFFICE_NOT_FOUND = "未检测到 LibreOffice，请先安装 LibreOffice 后再使用 Word 转 PDF 功能。"
LOGGER = logging.getLogger(__name__)


def find_soffice():
    candidates = [
        shutil.which("soffice"),
        shutil.which("libreoffice"),
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise RuntimeError(LIBREOFFICE_NOT_FOUND)


def convert_with_libreoffice(docx_path, output_dir):
    source = Path(docx_path).resolve()
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if not source.exists():
        raise ValueError("Word 文件不存在。")
    if source.suffix.lower() != ".docx":
        raise ValueError("请上传 .docx 格式文件。")

    soffice = find_soffice()
    with tempfile.TemporaryDirectory(prefix="family-pdf-helper-lo-") as profile_root:
        profile_dir = Path(profile_root) / "profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        command = [
            soffice,
            "--headless",
            "--nologo",
            "--nofirststartwizard",
            "--nodefault",
            "--nolockcheck",
            "--invisible",
            f"-env:UserInstallation={profile_dir.resolve().as_uri()}",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(source),
        ]

        LOGGER.info(
            "Starting LibreOffice DOCX conversion: soffice=%s input=%s output_dir=%s profile=%s",
            soffice,
            source,
            out_dir,
            profile_dir,
        )

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            LOGGER.error(
                "LibreOffice DOCX conversion timeout: soffice=%s input=%s output_dir=%s profile=%s",
                soffice,
                source,
                out_dir,
                profile_dir,
            )
            raise RuntimeError("Word 转 PDF 超时，请稍后再试。") from exc

        expected_pdf = out_dir / f"{source.stem}.pdf"
        pdf_exists = expected_pdf.exists()
        pdf_size = expected_pdf.stat().st_size if pdf_exists else 0
        LOGGER.info(
            "LibreOffice DOCX conversion finished: returncode=%s stdout=%r stderr=%r pdf_exists=%s pdf_size=%s",
            result.returncode,
            result.stdout,
            result.stderr,
            pdf_exists,
            pdf_size,
        )

        if result.returncode != 0 or not pdf_exists:
            LOGGER.error(
                "LibreOffice DOCX conversion failed: soffice=%s input=%s output_dir=%s profile=%s returncode=%s stdout=%r stderr=%r pdf_exists=%s pdf_size=%s",
                soffice,
                source,
                out_dir,
                profile_dir,
                result.returncode,
                result.stdout,
                result.stderr,
                pdf_exists,
                pdf_size,
            )
            message = result.stderr.strip() or result.stdout.strip() or "LibreOffice 转换失败。"
            raise RuntimeError(f"Word 转 PDF 失败，请检查文件是否损坏，或稍后再试。{message}")

        return {
            "pdf_path": expected_pdf,
            "engine": "libreoffice",
            "warning": "",
        }
