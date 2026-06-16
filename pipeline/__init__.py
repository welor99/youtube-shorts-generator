"""
Pipeline orchestrator for the YouTube Shorts Generator.
Coordinates download -> transcription -> analysis -> editing.
"""

from pipeline.downloader import YouTubeDownloader
from pipeline.transcriber import AudioTranscriber
from pipeline.analyzer import SegmentAnalyzer
from pipeline.editor import ShortsEditor
import tempfile
import shutil
from pathlib import Path


class ShortsPipeline:
    """
    Full pipeline: YouTube URL -> finished Short.

    Usage:
        pipeline = ShortsPipeline(api_key="...", progress_callback=fn)
        out = pipeline.run("https://youtube.com/watch?v=...", "Educational")
    """

    def __init__(self, api_key="", llm_provider="OpenAI", llm_model=None,
                 whisper_model="base", progress_callback=None):
        self.api_key = api_key
        self.llm_provider = llm_provider
        self.llm_model = llm_model
        self.whisper_model = whisper_model
        self.pc = progress_callback or (lambda msg, pct: None)
        self.temp_dir = Path(tempfile.mkdtemp(prefix="ytshorts_"))

    def run(self, youtube_url, style="Educational"):
        """Execute every stage. Returns path to the generated .mp4."""
        try:
            self.pc("Downloading video...", 5)
            dl = YouTubeDownloader(output_dir=str(self.temp_dir), progress_callback=self.pc)
            video_path, audio_path = dl.download_video(youtube_url)

            self.pc("Transcribing audio (this may take a while)...", 45)
            tr = AudioTranscriber(model_size=self.whisper_model, progress_callback=self.pc)
            segments = tr.transcribe(audio_path)

            self.pc("Analyzing transcript with AI...", 70)
            an = SegmentAnalyzer(
                api_key=self.api_key,
                provider=self.llm_provider,
                model=self.llm_model,
                progress_callback=self.pc,
            )
            segment_info = an.find_best_segment(segments, style)

            self.pc("Editing video...", 75)
            ed = ShortsEditor(output_dir="Output", progress_callback=self.pc)
            output_path = ed.create_short(video_path, audio_path, segments, segment_info, style)

            self.pc(f"Done! Saved to: {output_path}", 100)
            return output_path

        except Exception:
            self.pc("Pipeline failed — check the error message above.", -1)
            raise

        finally:
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir, ignore_errors=True)
