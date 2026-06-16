"""
Audio transcription using faster-whisper.
Returns segments with word-level timestamps needed for animated subtitles.
"""

from faster_whisper import WhisperModel


class AudioTranscriber:
    """Transcribes a WAV audio file and returns timestamped word segments."""

    def __init__(self, model_size="base", device="cpu", compute_type="int8", progress_callback=None):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.pc = progress_callback
        self._model = None

    def _load_model(self):
        if self._model is None:
            if self.pc:
                self.pc(f"Loading Whisper model ({self.model_size})...", 48)
            self._model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)

    def transcribe(self, audio_path):
        """
        Run transcription. Returns a list of segment dicts.

        Each segment:
            {'start': float, 'end': float, 'text': str,
             'words': [{'word': str, 'start': float, 'end': float}, ...]}
        """
        self._load_model()
        if self.pc:
            self.pc("Transcribing audio...", 50)

        segments_gen, _info = self._model.transcribe(
            audio_path,
            word_timestamps=True,
            vad_filter=True,
            language="en",
        )

        result = []
        for seg in segments_gen:
            entry = {'start': seg.start, 'end': seg.end, 'text': seg.text.strip(), 'words': []}
            if seg.words:
                for w in seg.words:
                    entry['words'].append({'word': w.word.strip(), 'start': w.start, 'end': w.end})
            result.append(entry)

        if self.pc:
            self.pc("Transcription complete.", 70)
        return result

    @staticmethod
    def get_full_text(segments):
        """Concatenate all segment text into a single string."""
        return ' '.join(s['text'] for s in segments)
