import os

VALID_DOCX_CONVERTERS = {"auto", "onlyoffice", "libreoffice"}


def get_docx_converter_mode():
    mode = os.getenv("DOCX_CONVERTER", "auto").strip().lower()
    if mode not in VALID_DOCX_CONVERTERS:
        return "auto"
    return mode


def get_onlyoffice_converter_url():
    return os.getenv("ONLYOFFICE_CONVERTER_URL", "").strip().rstrip("/")


def get_public_base_url():
    return os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")


def get_onlyoffice_file_base_url():
    return os.getenv("ONLYOFFICE_FILE_BASE_URL", "").strip().rstrip("/")
