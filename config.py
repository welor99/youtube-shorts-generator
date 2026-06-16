"""
Configuration and settings management for the YouTube Shorts Generator.
Handles API keys, style definitions, and application settings persistence.
"""

import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".youtube_shorts_generator"
CONFIG_FILE = CONFIG_DIR / "config.json"

STYLES = {
    "Educational": {
        "prompt": (
            "Find the most educational and informative 30-60 second segment "
            "that explains a key concept, provides valuable insight, or delivers "
            "an 'aha' moment. Look for segments with clear explanations, "
            "definitions, or step-by-step instructions."
        ),
        "description": "Key explanations and insights from educational content"
    },
    "Gaming Highlights": {
        "prompt": (
            "Find the most exciting and action-packed 30-60 second segment "
            "suitable for a gaming highlight. Look for moments of victory, "
            "dramatic gameplay, funny reactions, or impressive skill displays."
        ),
        "description": "Action-packed or funny gaming moments"
    },
    "Podcast Clip": {
        "prompt": (
            "Find the most viral-worthy 30-60 second podcast clip. Look for "
            "controversial opinions, hot takes, emotional stories, or highly "
            "engaging storytelling moments that would make people stop scrolling."
        ),
        "description": "Viral-worthy podcast moments and hot takes"
    },
    "Faceless Video": {
        "prompt": (
            "Find a visually interesting or highly informative 30-60 second "
            "segment that works well without a visible speaker. Look for "
            "segments with strong visual elements, data presentations, or "
            "compelling narratives where the visuals tell the story."
        ),
        "description": "Visual-focused segments without speaking head"
    }
}

WHISPER_MODEL_SIZES = ["tiny", "base", "small", "medium", "large-v3"]

LLM_PROVIDERS = {
    "OpenAI": {
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"],
        "default_model": "gpt-4o-mini"
    },
    "DeepSeek": {
        "base_url": "https://api.deepseek.com/v1",
        "models": ["deepseek-chat", "deepseek-reasoner"],
        "default_model": "deepseek-chat"
    },
    "Groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "models": ["mixtral-8x7b-32768", "llama2-70b-4096", "llama-3.1-70b-versatile", "llama-3.1-8b-instant"],
        "default_model": "llama-3.1-70b-versatile"
    }
}


class Config:
    """Configuration manager that persists settings to ~/.youtube_shorts_generator/config.json."""

    def __init__(self):
        self.config = {}
        self.load()

    def load(self):
        """Load config from disk, creating defaults if missing."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)

        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, 'r') as f:
                    self.config = json.load(f)
            except (json.JSONDecodeError, IOError):
                self.config = {}

        defaults = {
            'llm_provider': 'OpenAI',
            'llm_model': 'gpt-4o-mini',
            'api_key': '',
            'whisper_model': 'base',
        }
        for key, val in defaults.items():
            self.config.setdefault(key, val)
        self.save()

    def save(self):
        """Write current config to disk."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, 'w') as f:
            json.dump(self.config, f, indent=2)

    def get(self, key, default=None):
        return self.config.get(key, default)

    def set(self, key, value):
        self.config[key] = value
        self.save()
