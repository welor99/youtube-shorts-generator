from pipeline.downloader import YouTubeDownloader
from pipeline.transcriber import AudioTranscriber
from pipeline.analyzer import SegmentAnalyzer
from pipeline.editor import ShortsEditor
import tempfile
import shutil
from pathlib import Path


class ShortsPipeline:
    def __init__(self, whisper_model="base", progress_callback=None):
        self.whisper_model = whisper_model
        self.pc = progress_callback or (lambda msg, pct: None)
        self.temp_dir = Path(tempfile.mkdtemp(prefix="ytshorts_"))

    def run(self, youtube_url, style="Educational", mode="auto",
            manual_start=None, manual_end=None, subtitle_opts=None):
        try:
            self.pc("Downloading video...", 5)
            dl = YouTubeDownloader(output_dir=str(self.temp_dir), progress_callback=self.pc)
            video_path, audio_path = dl.download_video(youtube_url)

            self.pc("Transcribing audio (this may take a while)...", 45)
            tr = AudioTranscriber(model_size=self.whisper_model, progress_callback=self.pc)
            segments = tr.transcribe(audio_path)

            if mode == "auto":
                self.pc("Analyzing transcript with Groq AI...", 70)
                an = SegmentAnalyzer(progress_callback=self.pc)
                segment_info = an.find_best_segment(segments, style)
            else:
                total_dur = segments[-1]['end'] if segments else 0
                start = max(0, float(manual_start or 0))
                end = min(total_dur, float(manual_end or total_dur))
                if end <= start:
                    end = min(start + 60, total_dur)
                segment_info = {'start': start, 'end': end, 'title': 'Custom Clip'}
                self.pc(f"Manual mode: {start:.1f}s - {end:.1f}s", 70)

            self.pc("Editing video...", 75)
            ed = ShortsEditor(output_dir="Output", progress_callback=self.pc)
            output_path = ed.create_short(
                video_path, audio_path, segments, segment_info, style,
                subtitle_opts=subtitle_opts or {},
            )

            self.pc("Done! Saved to: " + output_path, 100)
            return output_path

        except Exception:
            self.pc("Pipeline failed - check the error message above.", -1)
            raise

        finally:
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir, ignore_errors=True)
