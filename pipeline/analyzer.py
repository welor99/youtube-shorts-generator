"""
AI analysis module that selects the most engaging 30-60 second segment
from the transcript. Supports OpenAI / DeepSeek / Groq (OpenAI-compatible APIs).
"""

import requests
from config import STYLES, LLM_PROVIDERS


def _fallback_segment(segments, total_duration):
    """Pick the middle 45 seconds when no API key is available."""
    if not segments:
        return {'start': 0.0, 'end': 60.0, 'title': 'Clip'}
    mid = total_duration / 2
    return {'start': max(0.0, mid - 22.5), 'end': min(total_duration, mid + 22.5), 'title': 'Highlight'}


class SegmentAnalyzer:
    """Uses an LLM to locate the best clip for a Short."""

    def __init__(self, api_key="", provider="OpenAI", model=None, progress_callback=None):
        self.api_key = api_key
        self.provider = provider
        self.pc = progress_callback
        prov = LLM_PROVIDERS.get(provider, LLM_PROVIDERS['OpenAI'])
        self.model = model or prov['default_model']
        self.base_url = prov['base_url']

    def find_best_segment(self, segments, style="Educational"):
        """Ask the LLM which part of the transcript makes the best Short."""
        total_duration = segments[-1]['end'] if segments else 60.0
        if not self.api_key or self.api_key == 'placeholder':
            if self.pc:
                self.pc("No API key — using fallback (center of video).", 72)
            return _fallback_segment(segments, total_duration)

        if self.pc:
            self.pc("Analyzing transcript with AI...", 72)

        transcript = self._build_transcript(segments)
        prompt_cfg = STYLES.get(style, STYLES['Educational'])
        prompt = self._build_prompt(transcript, prompt_cfg['prompt'])
        raw = self._query_llm(prompt)
        result = self._parse(raw, total_duration)

        if self.pc:
            self.pc(f"Selected: {result['start']:.1f}s → {result['end']:.1f}s  —  {result['title']}", 75)
        return result

    def _build_transcript(self, segments):
        return '\n'.join(f"[{s['start']:.1f}s - {s['end']:.1f}s] {s['text']}" for s in segments)

    def _build_prompt(self, transcript, style_prompt):
        return (
            f"You are analyzing a YouTube transcript to find the best 30-60 second clip for a Short.\n\n"
            f"Style: {style_prompt}\n\n"
            f"TRANSCRIPT:\n{transcript}\n\n"
            f"Return ONLY:\n"
            f"START=<start_seconds>\n"
            f"END=<end_seconds>\n"
            f"TITLE=<catchy title under 60 chars>\n"
        )

    def _query_llm(self, prompt):
        headers = {'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json'}
        payload = {
            'model': self.model,
            'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0.3,
            'max_tokens': 150,
        }
        try:
            resp = requests.post(f'{self.base_url}/chat/completions', headers=headers, json=payload, timeout=30)
            resp.raise_for_status()
            return resp.json()['choices'][0]['message']['content'].strip()
        except Exception as e:
            raise RuntimeError(f"LLM request failed: {e}")

    def _parse(self, text, total_duration):
        start = 0.0
        end = min(60.0, total_duration)
        title = "Clip"
        for line in text.splitlines():
            line = line.strip()
            if line.startswith('START='):
                try:
                    start = float(line.split('=', 1)[1])
                except ValueError:
                    pass
            elif line.startswith('END='):
                try:
                    end = float(line.split('=', 1)[1])
                except ValueError:
                    pass
            elif line.startswith('TITLE='):
                title = line.split('=', 1)[1].strip() or title
        dur = end - start
        if dur < 20:
            end = min(start + 60, total_duration)
        elif dur > 120:
            end = start + 60
        return {'start': max(0.0, start), 'end': min(total_duration, end), 'title': title}
