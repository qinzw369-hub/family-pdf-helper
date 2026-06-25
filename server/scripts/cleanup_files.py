from pathlib import Path
import sys


SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR))

from utils.file_utils import cleanup_old_files  # noqa: E402


def main():
    uploads_removed = cleanup_old_files(SERVER_DIR / "uploads", hours=24)
    outputs_removed = cleanup_old_files(SERVER_DIR / "outputs", hours=24)
    print(f"uploads_removed={uploads_removed}")
    print(f"outputs_removed={outputs_removed}")


if __name__ == "__main__":
    main()
