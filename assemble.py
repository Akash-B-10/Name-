"""Concatenate all shot clips, overlay glowing kinetic captions, and mux AI audio."""
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "shots.json"
CLIPS_DIR = ROOT / "assets" / "clips"
AUDIO_PATH = ROOT / "assets" / "audio" / "voiceover.mp3"
CAPTIONS_PATH = ROOT / "config" / "captions.ass"
OUT_VIDEO = ROOT / "output" / "final_video.mp4"


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    aspect = os.getenv("ASPECT_RATIO", cfg.get("default_aspect", "1:1"))
    width, height = (1080, 1920) if aspect == "9:16" else (1080, 1080)

    clips = [CLIPS_DIR / s["filename"] for s in cfg["shots"]]
    missing = [str(c) for c in clips if not c.exists()]
    if missing:
        raise FileNotFoundError(f"Missing shot clips: {missing}")
    if not AUDIO_PATH.exists():
        raise FileNotFoundError(f"Missing generated audio: {AUDIO_PATH}")

    OUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)
    concat_file = ROOT / "output" / "concat.txt"
    concat_file.write_text(
        "
".join(f"file '{c.resolve().as_posix()}'" for c in clips) + "
",
        encoding="utf-8",
    )

    # Escape path for FFmpeg ass filter
    ass_escaped = CAPTIONS_PATH.resolve().as_posix().replace(":", "\:")
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,ass='{ass_escaped}'"
    )

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-i", str(AUDIO_PATH),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        str(OUT_VIDEO),
    ]
    subprocess.run(cmd, check=True)
    print(f"[DONE] Rendered {OUT_VIDEO}")


if __name__ == "__main__":
    main()
