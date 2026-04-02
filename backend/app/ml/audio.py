import librosa
import subprocess
import tempfile
import os
from pathlib import Path

SUPPORTED_FORMATS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"}


def load_audio(file_path: str, target_sr: int = 16_000):
    """Normalize any audio format to mono float32 numpy array at target_sr."""
    ext = Path(file_path).suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported audio format: {ext}")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", file_path,
                "-ar", str(target_sr), "-ac", "1",
                "-f", "wav", tmp_path,
            ],
            check=True,
            capture_output=True,
        )
        audio, _ = librosa.load(tmp_path, sr=target_sr, mono=True)
        return audio
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
