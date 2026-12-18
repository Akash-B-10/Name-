# Supercar Tiger Paint — AI Video & Audio Remake Pipeline

Ready-to-run GitHub Actions project based on the `rea-video` 12-shot breakdown.

## What's Inside
- `VIDEO.md` — Shot-by-shot breakdown & Pixar 3D style/character anchors
- `config/shots.json` — Machine-readable shot timings, multi-character dialogue, voices, SFX, and AI prompts
- `config/captions.ass` — Glowing kinetic subtitle track
- `scripts/generate_audio.py` — Multi-character neural TTS (`edge-tts`, free, no API key) + procedural SFX mixer
- `scripts/generate_shots.py` — Calls your AI video API (`VIDEO_API_KEY` + `VIDEO_API_URL`) or renders animated storyboard clips automatically if no API key is configured
- `scripts/assemble.py` — Stitches clips, burns captions, and muxes audio into `output/final_video.mp4`

## Quick Start on GitHub
1. Upload all extracted files from this zip to your GitHub repository.
2. Create `.github/workflows/render-video.yml` using the workflow file provided separately.
3. Go to **Actions -> Render AI Video Remake -> Run workflow**.
   - Works out-of-the-box with free neural voiceover + animated fallback clips.
   - To use real AI-generated Pixar clips, either drop `shot_01.mp4`–`shot_12.mp4` into `assets/clips/` OR add `VIDEO_API_KEY` and `VIDEO_API_URL` in **Settings -> Secrets and variables -> Actions**.
