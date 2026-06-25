import logging

from converters.conversion_config import get_docx_converter_mode
from converters.libreoffice_converter import LIBREOFFICE_NOT_FOUND, convert_with_libreoffice, find_soffice
from converters.onlyoffice_converter import convert_with_onlyoffice

LOGGER = logging.getLogger(__name__)
AUTO_FALLBACK_WARNING = "已使用普通转换，复杂排版可能存在差异"


def convert_docx_to_pdf(docx_path, output_dir):
    mode = get_docx_converter_mode()

    if mode == "onlyoffice":
        return convert_with_onlyoffice(docx_path, output_dir)

    if mode == "libreoffice":
        return convert_with_libreoffice(docx_path, output_dir)

    try:
        return convert_with_onlyoffice(docx_path, output_dir)
    except Exception as exc:
        LOGGER.warning("%s error=%r", AUTO_FALLBACK_WARNING, exc)
        result = convert_with_libreoffice(docx_path, output_dir)
        result["warning"] = AUTO_FALLBACK_WARNING
        return result
