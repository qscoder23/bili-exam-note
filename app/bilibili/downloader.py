from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path

from app.config import settings
from app.errors import BiliMetadataError

logger = logging.getLogger(__name__)


def download_audio(bvid: str, cid: int, output_dir: Path | None = None) -> Path:
    """Download audio for a B站 video using yt-dlp.

    Downloads best audio, converts to 16kHz mono WAV for ASR.
    Returns path to the downloaded audio file.
    """
    cache_dir = output_dir or Path(settings.cache_dir) / "audio"
    cache_dir.mkdir(parents=True, exist_ok=True)

    output_template = str(cache_dir / f"{bvid}_{cid}.%(ext)s")
    url = f"https://www.bilibili.com/video/{bvid}"

    # Step 1: Download best audio with yt-dlp
    cmd = [
        "yt-dlp",
        "-f", "bestaudio[ext=m4a]/bestaudio",
        "-o", output_template,
        "--no-playlist",
        "--no-warnings",
        url,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except FileNotFoundError:
        raise BiliMetadataError("yt-dlp not found")
    except subprocess.TimeoutExpired:
        raise BiliMetadataError("Audio download timed out")

    if result.returncode != 0:
        raise BiliMetadataError(f"Audio download failed: {result.stderr}")

    # Find the downloaded file
    m4a_path = cache_dir / f"{bvid}_{cid}.m4a"
    if not m4a_path.exists():
        # Try globbing
        candidates = list(cache_dir.glob(f"{bvid}_{cid}.*"))
        if candidates:
            m4a_path = candidates[0]
        else:
            raise BiliMetadataError(f"Downloaded audio not found at {m4a_path}")

    return m4a_path


def convert_to_wav(input_path: Path, output_path: Path | None = None) -> Path:
    """Convert audio to 16kHz mono WAV using ffmpeg."""
    if output_path is None:
        output_path = input_path.with_suffix(".wav")

    cmd = [
        "ffmpeg",
        "-i", str(input_path),
        "-ac", "1",
        "-ar", "16000",
        "-sample_fmt", "s16",
        "-y",
        str(output_path),
    ]

    try:
        subprocess.run(cmd, capture_output=True, check=True, timeout=120)
    except FileNotFoundError:
        raise BiliMetadataError("ffmpeg not found. Install ffmpeg and add to PATH.")
    except subprocess.CalledProcessError as exc:
        raise BiliMetadataError(f"ffmpeg conversion failed: {exc.stderr}")

    return output_path
