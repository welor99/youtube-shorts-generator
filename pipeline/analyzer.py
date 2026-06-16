import requests
from config import STYLES, GROQ_API_KEY


class SegmentAnalyzer:
    def __init__(self, progress_callback=None):
        self.pc = progress_callback

    def find_best_segment(self, segments, style="Educational"):
        total_duration = segments[-1]['end'] if segments else 60.0
        if self.pc:
            self.pc("Analyzing transcript with AI...", 72)

        transcript = self._build_transcript(segments)
        prompt_cfg = STYLES.get(style, STYLES['Educational'])
        prompt = self._build_prompt(transcript, prompt_cfg['prompt'])
        raw = self._query_groq(prompt)
        result = self._parse(raw, total_duration)

        if self.pc:
            self.pc(f"Selected: {result['start']:.1f}s - {result['end']:.1f}s - {result['title']}", 75)
        return result

    def _build_transcript(self, segments):
        return '\n'.join(f"[{s['start']:.1f}s - {s['end']:.1f}s] {s['text']}" for s in segments)

    def _build_prompt(self, transcript, style_prompt):
        return (
            f"You are an expert short-form video editor. Find the best 30-60 second clip "
            f"from this transcript for a viral YouTube Short.\n\n"
            f"Style: {style_prompt}\n\n"
            f"TRANSCRIPT:\n{transcript}\n\n"
            f"Return ONLY:\n"
            f"START=<start_seconds>\n"
            f"END=<end_seconds>\n"
            f"TITLE=<catchy title under 60 chars>\n"
        )

    def _query_groq(self, prompt):
        headers = {
            'Authorization': f'Bearer {GROQ_API_KEY}',
            'Content-Type': 'application/json',
        }
        payload = {
            'model': 'llama-3.3-70b-versatile',
            'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0.3,
            'max_tokens': 150,
        }
        try:
            resp = requests.post(
                'https://api.groq.com/openai/v1/chat/completions',
                headers=headers, json=payload, timeout=30,
            )
            resp.raise_for_status()
            return resp.json()['choices'][0]['message']['content'].strip()
        except Exception as e:
            raise RuntimeError(f"Groq AI analysis failed: {e}")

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
