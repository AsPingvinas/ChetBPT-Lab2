"""Download the pinned SmolLM2 GGUF model into the ignored models directory.

- Uses only the standard library (urllib).
- Shows download progress.
- Skips re-download if a plausible GGUF file already exists in models/.
- Prints a clear error if offline.
"""

from __future__ import annotations

import os
import sys
import urllib.error
import urllib.request

# Configuration (kept in sync with .env.example / PROJECT.md §6.1)
_MODEL_URL = (
    "https://huggingface.co/second-state/SmolLM2-1.7B-Instruct-GGUF/"
    "resolve/main/SmolLM2-1.7B-Instruct-Q4_K_M.gguf"
)
_MODELS_DIR = os.path.join(os.path.dirname(__file__), "..", "models")
_MODEL_FILE = os.path.join(_MODELS_DIR, "SmolLM2-1.7B-Instruct-Q4_K_M.gguf")
_MIN_FILE_SIZE = 900 * 1024 * 1024  # 900 MB


def _format_size(bytes_: int) -> str:
    """Format bytes into a human-readable size string (B, KB, MB, GB)."""
    for unit in ["B", "KB", "MB", "GB"]:
        if bytes_ < 1024:
            return f"{bytes_:.1f} {unit}"
        bytes_ /= 1024
    return f"{bytes_:.1f} TB"


def _exists_plausible() -> bool:
    """Return True if the model file already exists and exceeds the minimum size."""
    if not os.path.isfile(_MODEL_FILE):
        return False
    size = os.path.getsize(_MODEL_FILE)
    return size >= _MIN_FILE_SIZE


def _download_chunk(url: str, dest: str, reporthook=None) -> None:
    """Download a file, supporting resume if a partial file exists.

    If *dest* already exists and is smaller than the expected size, the download
    will resume from the existing position (servers that support Range requests).
    Otherwise it starts from the beginning.
    """
    # If a partial file exists and looks plausible, try to resume
    resume_size = 0
    if os.path.isfile(dest):
        resume_size = os.path.getsize(dest)
        if resume_size >= _MIN_FILE_SIZE:
            print(
                f"Model file already {_format_size(resume_size)} — skipping download."
            )
            return
        # Remove file that's too small to avoid confusion
        os.remove(dest)

    headers = {}
    if resume_size > 0:
        headers["Range"] = f"bytes={resume_size}-"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req) as response:
            total_size = response.headers.get("Content-Length")
            total_size = int(total_size) + resume_size if total_size else None
            downloaded = resume_size

            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "ab" if resume_size > 0 else "wb") as f:
                while True:
                    chunk = response.read(8192)
                    if not chunk:
                        break
                    downloaded += len(chunk)
                    f.write(chunk)
                    if reporthook:
                        reporthook(
                            downloaded, total_size or 0, downloaded - resume_size
                        )
    except urllib.error.HTTPError as e:
        # Server doesn't support Range; restart from scratch
        if resume_size > 0 and e.code == 416:
            # Range unsatisfiable, file may be complete already
            if os.path.getsize(dest) >= _MIN_FILE_SIZE:
                print("Model file appears complete.")
                return
            # Fall through to overwrite
            os.remove(dest)
            _download_chunk(url, dest, reporthook)
        else:
            raise
    except urllib.error.URLError as e:
        print(f"Failed to download model: {e}", file=sys.stderr)
        raise


def download_model() -> str:
    """Download the SmolLM2-1.7B-Instruct GGUF model to *models/*.

    Returns
    -------
    str
        Path to the downloaded model file.

    Raises
    ------
    urllib.error.URLError
        If the model cannot be reached or downloaded.
    """
    if _exists_plausible():
        print(
            f"Model file already exists at {_MODEL_FILE} ({_format_size(os.path.getsize(_MODEL_FILE))})."
        )
        return _MODEL_FILE

    print("Downloading SmolLM2-1.7B-Instruct Q4_K_M model...")
    print(f"URL: {_MODEL_URL}")
    print(f"Destination: {_MODEL_FILE}\n")

    _download_chunk(
        _MODEL_URL,
        _MODEL_FILE,
        reporthook=lambda consumed, total, delta: (
            None
            if total == 0
            else print(
                f"\rDownloaded {_format_size(consumed)} of {_format_size(total)} "
                f"({consumed / total * 100:.1f}%)",
            )
        ),
    )

    print()  # newline after progress bar
    size = os.path.getsize(_MODEL_FILE)
    print(f"Model downloaded: {_format_size(size)} at {_MODEL_FILE}")
    return _MODEL_FILE


if __name__ == "__main__":
    download_model()
