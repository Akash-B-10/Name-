"""Generate AI video clips via API (if VIDEO_API_KEY + VIDEO_API_URL are set)
or render stylized golden-hour animated storyboard shots as a zero-key fallback.
"""
import json
import os
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "shots.json"
CLIPS_DIR = ROOT / "assets" / "clips"
FRAMES_DIR = ROOT / "assets" / "clips" / "_frames"


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render_fallback_clip(shot: dict, width: int, height: int, fps: int, out_path: Path) -> None:
    """Create a rich gradient animated storyboard clip with Ken Burns zoom using Pillow + FFmpeg."""
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    img_path = FRAMES_DIR / f"shot_{shot['id']:02d}.png"

    c1, c2, c3 = [hex_to_rgb(c) for c in shot["palette"]]
    img = Image.new("RGB", (width, height), c1)
    draw = ImageDraw.Draw(img)

    # Vertical cinematic gradient
    for y in range(height):
        t = y / max(1, height - 1)
        if t < 0.65:
            k = t / 0.65
            r = int(c1[0] * (1 - k) + c2[0] * k)
            g = int(c1[1] * (1 - k) + c2[1] * k)
            b = int(c1[2] * (1 - k) + c2[2] * k)
        else:
            k = (t - 0.65) / 0.35
            r = int(c2[0] * (1 - k) + c3[0] * k)
            g = int(c2[1] * (1 - k) + c3[1] * k)
            b = int(c2[2] * (1 - k) + c3[2] * k)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Subtle stylized spotlight / golden-hour sun disc
    cx, cy = int(width * 0.5), int(height * 0.36)
    rad = int(min(width, height) * 0.24)
    draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=c3, outline=(255, 255, 255), width=4)

    # Dark cinematic glass card for shot info
    margin = int(width * 0.08)
    card_top = int(height * 0.56)
    card_bot = int(height * 0.84)
    draw.rounded_rectangle(
        [margin, card_top, width - margin, card_bot],
        radius=28,
        fill=(15, 18, 28),
        outline=c3,
        width=4,
    )

    f_badge = load_font(34)
    f_title = load_font(54)
    f_sub = load_font(30)

    draw.text((margin + 36, card_top + 28), f"SHOT {shot['id']:02d}  |  {shot['camera'].upper()}", fill=c3, font=f_badge)
    draw.text((margin + 36, card_top + 86), shot["title"], fill=(255, 255, 255), font=f_title)
    speaker = shot.get("speaker") or "VISUAL BEAT"
    draw.text((margin + 36, card_top + 162), f"Speaker: {speaker}", fill=(210, 218, 230), font=f_sub)

    img.save(img_path)

    dur = max(0.5, shot["end"] - shot["start"])
    frames = max(15, int(round(dur * fps)))

    # Smooth zoompan (Ken Burns) into MP4
    vf = (
        f"scale={width}:{height},"
        f"zoompan=z='min(zoom+0.0018,1.15)':d={frames}:"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"s={width}x{height}:fps={fps},format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(img_path),
            "-vf", vf, "-t", f"{dur:.2f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            str(out_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def call_video_api(shot: dict, out_path: Path, api_url: str, api_key: str) -> None:
    """Generic REST hook for AI video generators (Kling / MiniMax / Veo proxy)."""
    import requests

    dur = round(shot["end"] - shot["start"], 2)
    resp = requests.post(
        api_url,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"prompt": shot["prompt"], "duration": dur, "shot_id": shot["id"]},
        timeout=180,
    )
    resp.raise_for_status()
    data = resp.json()
    video_url = data.get("video_url") or data.get("url")
    if not video_url:
        raise RuntimeError(f"API response missing video_url for shot {shot['id']}: {data}")

    vid = requests.get(video_url, timeout=180)
    vid.raise_for_status()
    out_path.write_bytes(vid.content)
    time.sleep(1)


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    fps = cfg.get("fps", 30)
    aspect = os.getenv("ASPECT_RATIO", cfg.get("default_aspect", "1:1"))
    width, height = (1080, 1920) if aspect == "9:16" else (1080, 1080)

    api_key = os.getenv("VIDEO_API_KEY", "").strip()
    api_url = os.getenv("VIDEO_API_URL", "").strip()
    force_regen = os.getenv("FORCE_REGENERATE", "false").lower() == "true"

    CLIPS_DIR.mkdir(parents=True, exist_ok=True)

    for shot in cfg["shots"]:
        out_path = CLIPS_DIR / shot["filename"]
        if out_path.exists() and not force_regen:
            print(f"[SKIP] Using existing clip: {out_path.name}")
            continue

        if api_key and api_url:
            print(f"[API] Generating {out_path.name}...")
            call_video_api(shot, out_path, api_url, api_key)
        else:
            print(f"[ANIMATIC] Rendering fallback clip {out_path.name} ({width}x{height})...")
            render_fallback_clip(shot, width, height, fps, out_path)


if __name__ == "__main__":
    main()
