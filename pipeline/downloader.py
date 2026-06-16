"""
YouTube video downloader using yt-dlp.
Downloads best-quality MP4 video and extracts 16 kHz mono WAV audio.
"""

import subprocess
import yt_dlp
from pathlib import Path


class YouTubeDownloader:
    """Downloads a YouTube video and extracts its audio track for transcription."""

    def __init__(self, output_dir="downloads", progress_callback=None):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.pc = progress_callback

    def download_video(self, url):
        """
        Download the best-quality MP4 and extract 16 kHz mono WAV audio.

        Returns:
            tuple[str, str]: (video_file_path, audio_file_path)
        """
        video_path = self._download_video_file(url)
        if self.pc:
            self.pc("Extracting audio for transcription...", 40)
        audio_path = self._extract_audio(video_path)
        return video_path, audio_path

    def _download_video_file(self, url):
        """Use yt-dlp to grab the best available MP4 stream."""
        out_tmpl = str(self.output_dir / "input_video.%(ext)s")
        ydl_opts = {
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'outtmpl': out_tmpl,
            'merge_output_format': 'mp4',
            'quiet': True,
            'no_warnings': True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.extract_info(url, download=True)

        # Locate the downloaded file (yt-dlp may produce .mkv or .webm)
        video_path = self.output_dir / "input_video.mp4"
        if not video_path.exists():
            for f in self.output_dir.iterdir():
                if f.stem == "input_video" and f.suffix in ('.mp4', '.mkv', '.webm'):
                    video_path = f
                    break
        return str(video_path)

    def _extract_audio(self, video_path):
        """Convert video audio to 16 kHz mono WAV with ffmpeg."""
        audio_path = str(Path(video_path).with_suffix('.wav'))
        cmd = [
            'ffmpeg', '-i', video_path,
            '-vn',
            '-acodec', 'pcm_s16le',
            '-ar', '16000',
            '-ac', '1',
            '-y',
            audio_path,
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        return audio_path
