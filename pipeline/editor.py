"""
Video editor — crops to 9:16 with face-tracking, burns TikTok-style
animated subtitles, and renders the final Short.
"""

import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cv2
from moviepy.editor import VideoFileClip, AudioFileClip, CompositeVideoClip, VideoClip
from pathlib import Path


class ShortsEditor:
    """Crops, adds subtitles, and exports the finished Short."""

    TARGET_W = 720
    TARGET_H = 1280

    def __init__(self, output_dir="Output", progress_callback=None):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.pc = progress_callback
        self._face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_short(self, video_path, audio_path, segments, segment_info, style="Educational"):
        """Produce the final .mp4 Short."""
        start, end = segment_info['start'], segment_info['end']
        title = segment_info['title']

        self._progress(76, "Loading video…")
        video = VideoFileClip(video_path)

        self._progress(78, "Trimming to selected segment…")
        clip = video.subclip(start, end)

        self._progress(80, "Smart-cropping to 9:16 portrait…")
        clip = self._smart_crop(clip)

        self._progress(85, "Generating animated subtitles…")
        subs = self._create_subtitles(segments, start, end, (self.TARGET_W, self.TARGET_H))

        self._progress(90, "Compositing video + subtitles…")
        final = CompositeVideoClip([clip, subs])

        self._progress(92, "Rendering final MP4…")
        audio = AudioFileClip(audio_path).subclip(start, end)
        final = final.set_audio(audio)

        fname = self._sanitize(f"{title}_{style}.mp4")
        out_path = str(self.output_dir / fname)

        final.write_videofile(
            out_path,
            codec='libx264',
            audio_codec='aac',
            fps=30,
            preset='medium',
            bitrate='4000k',
            threads=4,
            logger=None,
        )

        for c in (video, final, audio):
            c.close()
        self._progress(100, "Done! Saved to: " + out_path)
        return out_path

    # ------------------------------------------------------------------
    # Smart crop — face-tracking 9:16
    # ------------------------------------------------------------------

    def _smart_crop(self, clip):
        """Pre-compute face positions, then crop + resize each frame."""
        fps = clip.fps
        dur = clip.duration
        total_frames = int(dur * fps)

        positions = self._precompute_face_positions(clip, total_frames, fps)
        crop_w = clip.size[1] * 9.0 / 16.0   # width of the 9:16 window

        def _crop_frame(get_frame, t):
            frame = (get_frame(t) * 255).astype(np.uint8) if get_frame(t).max() <= 1.0 else get_frame(t).astype(np.uint8)
            h, w = frame.shape[:2]
            idx = min(int(t * fps), total_frames - 1)
            cx, cy = positions.get(idx, (w // 2, h // 2))

            x1 = max(0, int(cx - crop_w / 2))
            x2 = min(w, x1 + int(crop_w))
            if x2 - x1 < int(crop_w):
                x1 = max(0, x2 - int(crop_w))
            cropped = frame[:, x1:x1 + int(crop_w)]
            return cv2.resize(cropped, (self.TARGET_W, self.TARGET_H))

        return clip.fl(_crop_frame)

    def _precompute_face_positions(self, clip, total_frames, fps):
        """Scan video at 1 Hz intervals to find face centers.  Interpolate + smooth."""
        positions = {}
        step = max(1, int(fps))

        for idx in range(0, total_frames, step):
            t = idx / fps
            frame = clip.get_frame(t)
            if frame is None:
                continue
            frame = (frame * 255).astype(np.uint8) if frame.max() <= 1.0 else frame.astype(np.uint8)
            center = self._detect_face(frame)
            if center:
                positions[idx] = center

        w, h = clip.size
        default = (w // 2, h // 2)
        if not positions:
            return {i: default for i in range(total_frames)}

        # interpolate
        all_pos = {}
        keys = sorted(positions.keys())
        for i in range(total_frames):
            if i in positions:
                all_pos[i] = positions[i]
            else:
                prev = max([k for k in keys if k <= i] or [keys[0]])
                nxt = min([k for k in keys if k >= i] or [keys[-1]])
                if prev == nxt:
                    all_pos[i] = positions[prev]
                else:
                    r = (i - prev) / (nxt - prev)
                    all_pos[i] = (
                        int(positions[prev][0] + r * (positions[nxt][0] - positions[prev][0])),
                        int(positions[prev][1] + r * (positions[nxt][1] - positions[prev][1])),
                    )
        return self._smooth(all_pos)

    def _detect_face(self, frame):
        """Return (cx, cy) of the largest face, or None."""
        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
        faces = self._face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
        if not len(faces):
            return None
        x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
        return (x + w // 2, y + h // 2)

    @staticmethod
    def _smooth(positions, window=5):
        """Moving-average smoother for face trajectory."""
        idxs = sorted(positions.keys())
        xs = np.convolve([positions[i][0] for i in idxs], np.ones(window) / window, mode='same')
        ys = np.convolve([positions[i][1] for i in idxs], np.ones(window) / window, mode='same')
        return {i: (max(0, int(xs[j])), max(0, int(ys[j]))) for j, i in enumerate(idxs)}

    # ------------------------------------------------------------------
    # Animated subtitles  (TikTok-style word-highlight)
    # ------------------------------------------------------------------

    def _create_subtitles(self, segments, seg_start, seg_end, size):
        """Return a VideoClip that renders animated word-highlight captions."""
        w, h = size
        words = self._collect_words(segments, seg_start, seg_end)

        if not words:
            return VideoClip(lambda t: np.zeros((h, w, 3), dtype=np.uint8), duration=seg_end - seg_start)

        # shift timestamps relative to the clip
        for wd in words:
            wd['start'] -= seg_start
            wd['end'] -= seg_start

        lines = self._group_lines(words, w)
        dur = seg_end - seg_start
        font_path = self._font_path()

        def _color_frame(t):
            img = Image.new('RGB', (w, h), (0, 0, 0))
            draw = ImageDraw.Draw(img)

            line = self._active_line(lines, t)
            if not line:
                return np.array(img, dtype=np.uint8)

            cur = self._current_word(line, t)
            fs = max(32, w // 25)
            font = ImageFont.truetype(font_path, fs)
            bold = ImageFont.truetype(font_path, fs + 4)

            full = ' '.join(wd['word'] for wd in line)
            tw = draw.textlength(full, font=font)
            lh = fs + 10
            ly = int(h * 0.82)
            lx = (w - tw) // 2

            # background pill
            pad = 20
            overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            od.rounded_rectangle(
                [max(0, lx - pad), ly - 5, min(w, lx + tw + pad), ly + lh + 5],
                radius=8, fill=(0, 0, 0, 160),
            )
            img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
            draw = ImageDraw.Draw(img)

            x = lx
            for wd in line:
                wt = wd['word']
                ww = draw.textlength(wt + ' ', font=font)
                if wd is cur:
                    draw.text((x, ly - 2), wt, fill='#FFD700', font=bold)
                elif wd['end'] <= t:
                    draw.text((x, ly), wt, fill='white', font=font)
                x += ww
            return np.array(img, dtype=np.uint8)

        def _mask_frame(t):
            mk = Image.new('L', (w, h), 0)
            md = ImageDraw.Draw(mk)
            line = self._active_line(lines, t)
            if not line:
                return np.array(mk, dtype=np.float64) / 255.0
            cur = self._current_word(line, t)
            fs = max(32, w // 25)
            font = ImageFont.truetype(font_path, fs)
            bold = ImageFont.truetype(font_path, fs + 4)
            full = ' '.join(wd['word'] for wd in line)
            tw = md.textlength(full, font=font)
            lh = fs + 10
            ly = int(h * 0.82)
            lx = (w - tw) // 2
            pad = 20
            md.rounded_rectangle(
                [max(0, lx - pad), ly - 5, min(w, lx + tw + pad), ly + lh + 5],
                radius=8, fill=255,
            )
            return np.array(mk, dtype=np.float64) / 255.0

        color_clip = VideoClip(_color_frame, duration=dur)
        mask_clip = VideoClip(_mask_frame, duration=dur, ismask=True)
        color_clip = color_clip.set_mask(mask_clip)
        return color_clip

    @staticmethod
    def _collect_words(segments, seg_start, seg_end):
        """Flatten word entries that fall within the segment window."""
        out = []
        for seg in segments:
            if seg['end'] < seg_start or seg['start'] > seg_end:
                continue
            for w in seg.get('words', []):
                if w['start'] >= seg_start and w['end'] <= seg_end:
                    out.append(dict(w))
        return out

    @staticmethod
    def _group_lines(words, frame_width, max_words=5, max_span=2.5, gap_thresh=0.4):
        """Group sequential words into visual lines for subtitles."""
        if not words:
            return []
        lines, cur = [], []
        for w in words:
            if not cur:
                cur = [w]
            else:
                gap = w['start'] - cur[-1]['end']
                span = w['end'] - cur[0]['start']
                if gap > gap_thresh or len(cur) >= max_words or span > max_span:
                    lines.append(cur)
                    cur = [w]
                else:
                    cur.append(w)
        if cur:
            lines.append(cur)
        return lines

    @staticmethod
    def _active_line(lines, t):
        for line in lines:
            if line[0]['start'] <= t <= line[-1]['end'] + 0.3:
                return line
        return None

    @staticmethod
    def _current_word(line, t):
        for wd in line:
            if wd['start'] <= t <= wd['end']:
                return wd
        return line[-1] if line else None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _font_path():
        candidates = [
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/ARIALBD.TTF",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        for p in candidates:
            if os.path.exists(p):
                return p
        return "arial.ttf"

    @staticmethod
    def _sanitize(name):
        for ch in '<>:"/\\|?*':
            name = name.replace(ch, '_')
        return name[:100]

    def _progress(self, pct, msg):
        if self.pc:
            self.pc(msg, pct)
