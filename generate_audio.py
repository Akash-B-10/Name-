"""Generate multi-character AI voiceover + procedural SFX and mix into voiceover.mp3."""
import asyncio
import json
import subprocess
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "shots.json"
TEMP_AUDIO = ROOT / "assets" / "audio" / "lines"
OUT_MP3 = ROOT / "assets" / "audio" / "voiceover.mp3"


async def synth_line(text: str, voice: str, rate: str, pitch: str, out_path: Path) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await communicate.save(str(out_path))


def make_sfx(kind: str, out_path: Path) -> bool:
    """Create lightweight procedural SFX using FFmpeg filters so no external SFX assets are required."""
    if kind == "splash":
        flt = "anoisesrc=d=0.45:c=pink:a=0.45,lowpass=f=1400,afade=t=out:st=0.1:d=0.35"
    elif kind == "drip":
        flt = "sine=f=680:d=0.18,afade=t=out:st=0.04:d=0.14,volume=0.35"
    elif kind == "brush":
        flt = "anoisesrc=d=0.35:c=white:a=0.22,bandpass=f=900:w=500,afade=t=in:d=0.05,afade=t=out:st=0.15:d=0.2"
    elif kind == "reveal":
        flt = "sine=f=523.25:d=0.6,afade=t=in:d=0.04,afade=t=out:st=0.25:d=0.35,volume=0.3"
    elif kind == "boom":
        flt = "sine=f=75:d=0.55,afade=t=out:st=0.08:d=0.47,volume=0.55"
    else:
        return False

    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", flt,
            "-ar", "44100", "-ac", "2", str(out_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


async def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    characters = cfg["characters"]
    shots = cfg["shots"]
    total_duration = max(s["end"] for s in shots)

    TEMP_AUDIO.mkdir(parents=True, exist_ok=True)
    OUT_MP3.parent.mkdir(parents=True, exist_ok=True)

    events = []  # (delay_ms, filepath, volume)

    for shot in shots:
        sid = shot["id"]
        start_ms = int(shot["start"] * 1000)

        if shot.get("sfx"):
            sfx_path = TEMP_AUDIO / f"sfx_{sid:02d}_{shot['sfx']}.wav"
            if make_sfx(shot["sfx"], sfx_path):
                events.append((start_ms, sfx_path, 0.75))

        speaker = shot.get("speaker")
        dialogue = (shot.get("dialogue") or "").strip()
        if speaker and dialogue:
            c = characters[speaker]
            line_path = TEMP_AUDIO / f"shot_{sid:02d}_a.mp3"
            print(f"[TTS] Shot {sid:02d} ({speaker}): {dialogue}")
            await synth_line(dialogue, c["voice"], c["rate"], c["pitch"], line_path)
            events.append((start_ms + 80, line_path, 1.0))

        d2 = shot.get("dialogue_2")
        if d2 and d2.get("text"):
            c2 = characters[d2["speaker"]]
            line2_path = TEMP_AUDIO / f"shot_{sid:02d}_b.mp3"
            print(f"[TTS] Shot {sid:02d} ({d2['speaker']}): {d2['text']}")
            await synth_line(d2["text"], c2["voice"], c2["rate"], c2["pitch"], line2_path)
            delay2_ms = start_ms + int(d2.get("delay", 1.0) * 1000)
            events.append((delay2_ms, line2_path, 1.0))

    # Build FFmpeg amix filter graph over a silent base bed
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-t", f"{total_duration:.2f}",
        "-i", "anullsrc=r=44100:cl=stereo",
    ]
    for _, path, _ in events:
        cmd.extend(["-i", str(path)])

    filter_parts = []
    mix_labels = ["[0:a]"]
    for idx, (delay_ms, _, vol) in enumerate(events, start=1):
        lbl = f"[a{idx}]"
        filter_parts.append(
            f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
            f"volume={vol},adelay={delay_ms}|{delay_ms}{lbl}"
        )
        mix_labels.append(lbl)

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11[outa]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[outa]",
        "-c:a", "libmp3lame", "-b:a", "192k",
        str(OUT_MP3),
    ])

    subprocess.run(cmd, check=True)
    print(f"[AUDIO] Generated {OUT_MP3} ({total_duration:.2f}s)")


if __name__ == "__main__":
    asyncio.run(main())
