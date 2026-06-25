import json
import logging
import os
import re
import socket
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from converters.conversion_config import get_onlyoffice_converter_url, get_onlyoffice_file_base_url, get_public_base_url

ONLYOFFICE_ERROR = "OnlyOffice 转换失败，请检查 Document Server、PUBLIC_BASE_URL 和字体配置。"
ONLYOFFICE_DOWNLOAD_ERROR = "OnlyOffice 转换失败：Document Server 无法下载源文件。请检查 PUBLIC_BASE_URL、/internal/uploads/{filename} 是否公网可访问。"
ONLYOFFICE_TIMEOUT_ERROR = "OnlyOffice 转换超时：当前等待 {timeout} 秒仍未完成，文档可能较大或排版复杂。"
PUBLIC_URL_ERROR = "PUBLIC_BASE_URL 文件访问失败。"
LOGGER = logging.getLogger(__name__)

try:
    import requests
except ImportError:
    requests = None


def _conversion_endpoint(converter_url):
    if converter_url.endswith("/converter"):
        return converter_url
    return urljoin(f"{converter_url}/", "converter")


def _public_docx_url(public_base_url, filename):
    return f"{public_base_url}/internal/uploads/{quote(filename)}"


def _body_preview(text, limit=1000):
    return (text or "")[:limit]


def _should_verify_public_url():
    return os.getenv("ONLYOFFICE_VERIFY_PUBLIC_URL", "false").strip().lower() == "true"


def _read_timeout_env(name, default_value):
    raw_value = os.getenv(name, str(default_value)).strip()
    try:
        timeout = int(raw_value)
    except ValueError:
        LOGGER.warning("Invalid %s=%r, using default %s", name, raw_value, default_value)
        return default_value
    if timeout <= 0:
        LOGGER.warning("Invalid %s=%r, using default %s", name, raw_value, default_value)
        return default_value
    return timeout


def _convert_timeout():
    return _read_timeout_env("ONLYOFFICE_CONVERT_TIMEOUT", 600)


def _download_timeout():
    return _read_timeout_env("ONLYOFFICE_DOWNLOAD_TIMEOUT", 300)


def _response_headers(headers):
    return {key: value for key, value in headers.items()}


def _verify_input_url(input_url):
    if requests:
        response = requests.get(input_url, timeout=20)
        text_preview = response.text[:100]
        headers = dict(response.headers)
        content_length = headers.get("content-length") or len(response.content)
        LOGGER.info(
            "OnlyOffice input URL self-check: input_url=%s status_code=%s content_type=%s content_length=%s body_preview=%r",
            input_url,
            response.status_code,
            headers.get("content-type", ""),
            content_length,
            text_preview,
        )
        if response.status_code != 200:
            raise RuntimeError(PUBLIC_URL_ERROR)
        if "text/html" in headers.get("content-type", "").lower():
            raise RuntimeError(PUBLIC_URL_ERROR)
        return

    request = Request(input_url, headers={"User-Agent": "family-pdf-helper/1.0"}, method="GET")
    try:
        with urlopen(request, timeout=20) as response:
            status_code = response.status
            headers = _response_headers(response.headers)
            content = response.read(1024)
    except HTTPError as exc:
        body = exc.read(100).decode("utf-8", errors="replace")
        LOGGER.error(
            "OnlyOffice input URL self-check failed: input_url=%s status_code=%s content_type=%s content_length=%s body_preview=%r",
            input_url,
            exc.code,
            exc.headers.get("content-type", ""),
            exc.headers.get("content-length", ""),
            body,
        )
        raise RuntimeError(PUBLIC_URL_ERROR) from exc
    except URLError as exc:
        LOGGER.error("OnlyOffice input URL self-check failed: input_url=%s error=%r", input_url, exc)
        raise RuntimeError(PUBLIC_URL_ERROR) from exc

    body_preview = content[:100].decode("utf-8", errors="replace")
    LOGGER.info(
        "OnlyOffice input URL self-check: input_url=%s status_code=%s content_type=%s content_length=%s body_preview=%r",
        input_url,
        status_code,
        headers.get("content-type", ""),
        headers.get("content-length", len(content)),
        body_preview,
    )
    if status_code != 200:
        raise RuntimeError(PUBLIC_URL_ERROR)
    if "text/html" in headers.get("content-type", "").lower():
        raise RuntimeError(PUBLIC_URL_ERROR)


def _parse_json_response(body):
    data = json.loads(body)
    return {
        "error": data.get("error") or data.get("Error"),
        "end_convert": data.get("endConvert") or data.get("EndConvert"),
        "percent": data.get("percent") or data.get("Percent"),
        "file_url": data.get("fileUrl") or data.get("fileurl") or data.get("FileUrl") or data.get("file_url"),
    }


def _parse_xml_response(body):
    root = ElementTree.fromstring(body)

    def find_text(*names):
        for name in names:
            node = root.find(name)
            if node is not None and node.text:
                return node.text.strip()
        return None

    return {
        "error": find_text("Error", "error"),
        "end_convert": find_text("EndConvert", "endConvert"),
        "percent": find_text("Percent", "percent"),
        "file_url": find_text("FileUrl", "fileUrl", "fileurl"),
    }


def _parse_onlyoffice_response(body):
    text = body.strip()
    if not text:
        raise ValueError("OnlyOffice response is empty.")
    if text.startswith("<"):
        return _parse_xml_response(text)
    return _parse_json_response(text)


def _is_end_convert(value):
    if value is True:
        return True
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return False


def _is_timeout_error(exc):
    return str(exc).startswith("OnlyOffice 转换超时")


def _timeout_error(timeout):
    return RuntimeError(ONLYOFFICE_TIMEOUT_ERROR.format(timeout=timeout))


def _post_conversion_request(endpoint, payload, timeout):
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, _response_headers(response.headers), response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        return exc.code, _response_headers(exc.headers), exc.read().decode("utf-8", errors="replace")
    except (TimeoutError, socket.timeout) as exc:
        LOGGER.exception("OnlyOffice conversion request timed out: endpoint=%s timeout=%s", endpoint, timeout)
        raise _timeout_error(timeout) from exc
    except URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            LOGGER.exception("OnlyOffice conversion request timed out: endpoint=%s timeout=%s", endpoint, timeout)
            raise _timeout_error(timeout) from exc
        raise


def _safe_convert_key(source):
    raw_key = f"{source.stem}-{source.stat().st_size}-{uuid.uuid4().hex[:8]}"
    return re.sub(r"[^A-Za-z0-9_-]+", "-", raw_key).strip("-_") or f"docx-{uuid.uuid4().hex[:8]}"


def _unique_output_path(out_dir, stem):
    output_path = out_dir / f"{stem}.pdf"
    if output_path.exists():
        output_path = out_dir / f"{stem}_{uuid.uuid4().hex[:8]}.pdf"
    return output_path


def _http_get_bytes(url, timeout):
    if requests:
        try:
            response = requests.get(url, timeout=timeout)
            return response.status_code, dict(response.headers), response.content
        except Exception as exc:
            if exc.__class__.__name__ in {"Timeout", "ReadTimeout", "ConnectTimeout"}:
                LOGGER.exception("OnlyOffice PDF download timed out: url=%s timeout=%s", url, timeout)
                raise _timeout_error(timeout) from exc
            raise

    request = Request(url, headers={"User-Agent": "family-pdf-helper/1.0"}, method="GET")
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, _response_headers(response.headers), response.read()
    except HTTPError as exc:
        return exc.code, _response_headers(exc.headers), exc.read()
    except (TimeoutError, socket.timeout) as exc:
        LOGGER.exception("OnlyOffice PDF download timed out: url=%s timeout=%s", url, timeout)
        raise _timeout_error(timeout) from exc
    except URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            LOGGER.exception("OnlyOffice PDF download timed out: url=%s timeout=%s", url, timeout)
            raise _timeout_error(timeout) from exc
        raise


def _decode_preview(content, limit=300):
    return content[:limit].decode("utf-8", errors="replace")


def _download_pdf(file_url, output_path, timeout):
    try:
        status_code, headers, content = _http_get_bytes(file_url, timeout=timeout)
    except URLError as exc:
        LOGGER.error("OnlyOffice PDF download request failed: file_url=%s output_path=%s error=%r", file_url, output_path, exc)
        raise RuntimeError(ONLYOFFICE_ERROR) from exc

    if status_code != 200:
        LOGGER.error(
            "OnlyOffice PDF download failed: file_url=%s status_code=%s response_headers=%s response_preview=%r",
            file_url,
            status_code,
            headers,
            _decode_preview(content),
        )
        raise RuntimeError(ONLYOFFICE_ERROR)

    output_path.write_bytes(content)
    if not output_path.exists() or output_path.stat().st_size <= 0:
        LOGGER.error("OnlyOffice PDF download wrote empty file: file_url=%s output_path=%s", file_url, output_path)
        raise RuntimeError(ONLYOFFICE_ERROR)

    header = output_path.read_bytes()[:4]
    if header != b"%PDF":
        LOGGER.error(
            "OnlyOffice PDF download returned non-PDF content: file_url=%s output_path=%s response_headers=%s response_preview=%r",
            file_url,
            output_path,
            headers,
            _decode_preview(content),
        )
        output_path.unlink(missing_ok=True)
        raise RuntimeError(ONLYOFFICE_ERROR)


def convert_with_onlyoffice(docx_path, output_dir):
    converter_url = get_onlyoffice_converter_url()
    public_base_url = get_public_base_url()
    file_base_url = get_onlyoffice_file_base_url() or public_base_url
    if not converter_url or not file_base_url:
        raise RuntimeError(ONLYOFFICE_ERROR)

    source = Path(docx_path).resolve()
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if not source.exists():
        raise ValueError("Word 文件不存在。")
    if source.stat().st_size <= 0:
        raise ValueError("Word 文件为空。")
    if source.suffix.lower() != ".docx":
        raise ValueError("请上传 .docx 格式文件。")

    input_url = _public_docx_url(file_base_url, source.name)
    verify_public_url = _should_verify_public_url()
    convert_timeout = _convert_timeout()
    download_timeout = _download_timeout()
    LOGGER.info(
        "OnlyOffice source file resolved: docx_path=%s docx_filename=%s input_url=%s exists=%s file_size=%s verify_public_url=%s convert_timeout=%s download_timeout=%s",
        source,
        source.name,
        input_url,
        source.exists(),
        source.stat().st_size if source.exists() else 0,
        verify_public_url,
        convert_timeout,
        download_timeout,
    )
    endpoint = _conversion_endpoint(converter_url)
    if verify_public_url:
        try:
            _verify_input_url(input_url)
        except Exception as exc:
            LOGGER.warning(
                "PUBLIC_BASE_URL self-check failed, but conversion will continue and let OnlyOffice fetch the file: input_url=%s error=%r",
                input_url,
                exc,
            )
    LOGGER.info(
        "OnlyOffice config: converter_url=%s public_base_url=%s file_base_url=%s",
        converter_url,
        public_base_url,
        file_base_url,
    )

    retry_delays = [1, 3, 6]
    last_error = None
    file_url = ""
    for attempt in range(1, 4):
        payload = {
            "async": False,
            "filetype": "docx",
            "outputtype": "pdf",
            "title": source.name,
            "key": _safe_convert_key(source),
            "url": input_url,
        }
        LOGGER.info(
            "Starting OnlyOffice DOCX conversion: attempt=%s converter_endpoint=%s convert_timeout=%s download_timeout=%s input_url=%s verify_public_url=%s source_path=%s source_exists=%s source_size=%s request_payload=%s",
            attempt,
            endpoint,
            convert_timeout,
            download_timeout,
            input_url,
            verify_public_url,
            source,
            source.exists(),
            source.stat().st_size if source.exists() else 0,
            payload,
        )

        try:
            status, response_headers, body = _post_conversion_request(endpoint, payload, convert_timeout)
        except RuntimeError as exc:
            last_error = exc
            if _is_timeout_error(exc) and attempt < 3:
                delay = retry_delays[attempt - 1]
                LOGGER.warning("OnlyOffice conversion timed out, retrying: attempt=%s delay=%s error=%s", attempt, delay, exc)
                time.sleep(delay)
                continue
            raise
        except URLError as exc:
            last_error = exc
            if attempt < 3:
                delay = retry_delays[attempt - 1]
                LOGGER.warning("OnlyOffice request failed, retrying: attempt=%s delay=%s error=%r", attempt, delay, exc)
                time.sleep(delay)
                continue
            LOGGER.error(
                "OnlyOffice request failed: converter_url=%s public_base_url=%s file_base_url=%s input_url=%s request_payload=%s error=%r",
                converter_url,
                public_base_url,
                file_base_url,
                input_url,
                payload,
                exc,
            )
            raise RuntimeError(ONLYOFFICE_ERROR) from exc

        try:
            data = _parse_onlyoffice_response(body)
        except (json.JSONDecodeError, ElementTree.ParseError, ValueError) as exc:
            LOGGER.error(
                "OnlyOffice response parse failed: converter_url=%s public_base_url=%s file_base_url=%s input_url=%s request_payload=%s response_status=%s response_headers=%s response_body=%s parsed_error_code=%s",
                converter_url,
                public_base_url,
                file_base_url,
                input_url,
                payload,
                status,
                response_headers,
                _body_preview(body, 3000),
                "",
            )
            raise RuntimeError(ONLYOFFICE_ERROR) from exc

        parsed_error_code = str(data.get("error") or "").strip()
        parsed_end_convert = data.get("end_convert")
        parsed_percent = data.get("percent")
        file_url = data.get("file_url")
        LOGGER.info(
            "OnlyOffice response: attempt=%s response_status=%s response_content_type=%s response_body=%s parsed_file_url=%s parsed_end_convert=%s parsed_percent=%s parsed_error=%s",
            attempt,
            status,
            response_headers.get("Content-Type") or response_headers.get("content-type", ""),
            _body_preview(body, 3000),
            file_url,
            parsed_end_convert,
            parsed_percent,
            parsed_error_code,
        )
        has_error = parsed_error_code not in ("", "0")
        if status < 200 or status >= 300 or has_error:
            LOGGER.error(
                "OnlyOffice conversion failed: attempt=%s converter_url=%s public_base_url=%s file_base_url=%s input_url=%s request_payload=%s response_status=%s response_headers=%s response_body=%s parsed_error_code=%s",
                attempt,
                converter_url,
                public_base_url,
                file_base_url,
                input_url,
                payload,
                status,
                response_headers,
                _body_preview(body, 3000),
                parsed_error_code,
            )
            if parsed_error_code == "-4" and attempt < 3:
                delay = retry_delays[attempt - 1]
                LOGGER.warning("OnlyOffice returned error=-4, retrying: attempt=%s delay=%s", attempt, delay)
                time.sleep(delay)
                continue
            if parsed_error_code == "-8":
                raise RuntimeError(ONLYOFFICE_DOWNLOAD_ERROR.format(filename=source.name))
            raise RuntimeError(ONLYOFFICE_ERROR)

        if not _is_end_convert(parsed_end_convert):
            LOGGER.error(
                "OnlyOffice conversion did not finish: converter_endpoint=%s input_url=%s request_payload=%s response_status=%s response_headers=%s response_body=%s parsed_file_url=%s parsed_end_convert=%s parsed_percent=%s parsed_error=%s",
                endpoint,
                input_url,
                payload,
                status,
                response_headers,
                _body_preview(body, 3000),
                file_url,
                parsed_end_convert,
                parsed_percent,
                parsed_error_code,
            )
            raise RuntimeError(ONLYOFFICE_ERROR)

        if not file_url:
            LOGGER.error(
                "OnlyOffice response missing fileUrl: converter_url=%s public_base_url=%s file_base_url=%s input_url=%s request_payload=%s response_status=%s response_headers=%s response_body=%s parsed_error_code=%s",
                converter_url,
                public_base_url,
                file_base_url,
                input_url,
                payload,
                status,
                response_headers,
                _body_preview(body, 3000),
                parsed_error_code,
            )
            raise RuntimeError(ONLYOFFICE_ERROR)
        break
    else:
        raise RuntimeError(str(last_error) if last_error else ONLYOFFICE_ERROR)

    output_path = _unique_output_path(out_dir, source.stem)
    _download_pdf(file_url, output_path, download_timeout)

    pdf_size = output_path.stat().st_size if output_path.exists() else 0
    LOGGER.info(
        "OnlyOffice PDF downloaded: file_url=%s output_pdf_path=%s output_pdf_size=%s",
        file_url,
        output_path,
        pdf_size,
    )
    if pdf_size <= 0:
        raise RuntimeError(ONLYOFFICE_ERROR)

    return {
        "pdf_path": output_path,
        "engine": "onlyoffice",
        "warning": "",
    }
