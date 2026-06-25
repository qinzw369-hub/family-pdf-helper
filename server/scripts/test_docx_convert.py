import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from converters.docx_to_pdf import convert_docx_to_pdf


def main():
    if len(sys.argv) != 2:
        print("Usage: python server/scripts/test_docx_convert.py /path/to/file.docx")
        raise SystemExit(2)

    docx_path = Path(sys.argv[1]).expanduser().resolve()
    output_dir = PROJECT_ROOT / "outputs"
    result = convert_docx_to_pdf(docx_path, output_dir)
    pdf_path = Path(result["pdf_path"])
    print(f"PDF: {pdf_path}")
    print(f"Engine: {result.get('engine', '')}")
    print(f"Warning: {result.get('warning', '')}")
    print(f"Size: {pdf_path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
