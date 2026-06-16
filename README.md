# YouTube Shorts Generator

Desktop GUI app to generate YouTube Shorts from long-form videos. Built with CustomTkinter.

**Groq AI is built-in — no API key needed, no setup required.**

## Features

- **Auto Mode** — Groq AI (Llama 3.3 70B) selects the best 30-60 second clip from the transcript. Works immediately, zero configuration.
- **Manual Mode** — Choose exact start/end times yourself.
- **Animated Word-Highlight Subtitles** — TikTok-style captions that highlight each word as it's spoken.
- **Customizable Subtitles** — Adjust font size, position, highlight color, and background opacity.
- **Face-Tracking Smart Crop** — Auto-crops to 9:16 portrait while keeping faces centered.
- **Multiple Styles** — Educational, Gaming Highlights, Podcast Clip, Faceless Video.

## Requirements

- Python 3.8+
- ffmpeg (in PATH)

## Installation

```
pip install -r requirements.txt
```

Make sure ffmpeg is installed and available in your PATH.

## Usage

```
python main.py
```

1. Paste a YouTube URL
2. Select **Auto** (AI selects best clip) or **Manual** (set start/end times)
3. Pick a style
4. Click Generate

No API keys, no accounts, no configuration needed.
