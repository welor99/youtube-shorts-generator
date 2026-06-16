# YouTube Shorts Generator

Desktop GUI app to generate YouTube Shorts from long-form videos. Built with CustomTkinter.

## Features

- **Auto Mode** — AI selects the best 30-60 second clip using an LLM (OpenAI/DeepSeek/Groq). Requires an API key.
- **Manual Mode** — Choose exact start/end times yourself. No API key needed.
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
2. Select **Auto** (needs API key) or **Manual** (set start/end times)
3. Pick a style
4. Click Generate

## API Keys (Auto Mode Only)

Auto mode needs an LLM API key. Supported providers:
- **OpenAI** — https://platform.openai.com/api-keys
- **DeepSeek** — https://platform.deepseek.com/api_keys
- **Groq** — https://console.groq.com/keys (free tier available)

Manual mode works without any API key.
