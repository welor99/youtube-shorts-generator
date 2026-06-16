import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cv2
from moviepy.editor import VideoFileClip, AudioFileClip, CompositeVideoClip, VideoClip
from pathlib import Path


def _find_ffmpeg():
    candidates = [
        r"C:\Python314\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe",
        r"C:\Users\Admin\AppData\Local\Temp\opencode\ffmpeg\ffmpeg.exe",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    for p in os.environ.get("PATH", "").split(os.pathsep):
        exe = os.path.join(p.strip('"'), "ffmpeg.exe")
        if os.path.exists(exe):
            return exe
    return "ffmpeg"


FFMPEG = _find_ffmpeg()


class ShortsEditor:
    TARGET_W = 720
    TARGET_H = 1280

    def __init__(self, output_dir="Output", progress_callback=None):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.pc = progress_callback
        self._face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )

    def create_short(self, video_path, audio_path, segments, segment_info, style="Educational", subtitle_opts=None):
        start, end = segment_info['start'], segment_info['end']
        title = segment_info['title']
        opts = subtitle_opts or {}

        self._progress(76, "Cutting clip with ffmpeg...")
        cut_path = str(self.output_dir / "_cut.mp4")
        self._cut_clip(video_path, start, end, cut_path)

        self._progress(80, "Smart-cropping to 9:16 portrait...")
        cropped_path = str(self.output_dir / "_cropped.mp4")
        self._reframe_vertical(cut_path, cropped_path)

        self._progress(85, "Generating animated subtitles...")
        subs = self._create_subtitles(segments, start, end, (self.TARGET_W, self.TARGET_H), opts)

        self._progress(90, "Compositing video + subtitles...")
        clip = VideoFileClip(cropped_path)
        audio = AudioFileClip(audio_path).subclip(start, end)
        final = CompositeVideoClip([clip, subs]).set_audio(audio)

        self._progress(92, "Rendering final MP4...")
        fname = self._sanitize(f"{title}_{style}.mp4")
        out_path = str(self.output_dir / fname)
        final.write_videofile(
            out_path, codec='libx264', audio_codec='aac',
            fps=30, preset='medium', bitrate='4000k',
            threads=4, logger=None,
        )

        for c in (clip, final, audio):
            c.close()
        for f in [cut_path, cropped_path]:
            if os.path.exists(f):
                os.remove(f)
        self._progress(100, "Done! Saved to: " + out_path)
        return out_path

    def _cut_clip(self, video_path, start, end, out_path):
        cmd = [
            FFMPEG, '-y', '-loglevel', 'error',
            '-i', video_path,
            '-ss', f'{start:.3f}',
            '-to', f'{end:.3f}',
            '-c:v', 'libx264', '-preset', 'fast', '-crf', '20',
            '-c:a', 'aac', '-b:a', '128k',
            out_path,
        ]
        subprocess.run(cmd, check=True)

    def _reframe_vertical(self, in_path, out_path):
        cap = cv2.VideoCapture(in_path)
        src_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        src_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        target_ratio = 9.0 / 16.0
        if target_ratio < src_w / src_h:
            crop_h = src_h
            crop_w = int(crop_h * target_ratio)
        else:
            crop_w = src_w
            crop_h = int(crop_w / target_ratio)
        crop_w = max(2, crop_w - (crop_w % 2))
        crop_h = max(2, crop_h - (crop_h % 2))

        silent_path = out_path + ".silent.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(silent_path, fourcc, fps, (self.TARGET_W, self.TARGET_H))

        # Precompute face centers at 1 fps intervals
        positions = {}
        step = int(fps)
        for idx in range(0, total, step):
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = cap.read()
            if not ret:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self._face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            if len(faces) > 0:
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                positions[idx] = (x + w // 2, y + h // 2)

        cap.release()

        default_center = (src_w // 2, src_h // 2)
        keys = sorted(positions.keys())
        last_center = default_center

        cap = cv2.VideoCapture(in_path)
        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx in positions:
                last_center = positions[frame_idx]
            elif keys:
                prev = max([k for k in keys if k <= frame_idx] or [keys[0]])
                nxt = min([k for k in keys if k >= frame_idx] or [keys[-1]])
                if prev != nxt:
                    r = (frame_idx - prev) / (nxt - prev)
                    cx = int(positions[prev][0] + r * (positions[nxt][0] - positions[prev][0]))
                    cy = int(positions[prev][1] + r * (positions[nxt][1] - positions[prev][1]))
                    last_center = (cx, cy)

            cx, cy = last_center
            x0 = max(0, min(src_w - crop_w, cx - crop_w // 2))
            y0 = max(0, min(src_h - crop_h, cy - crop_h // 2))
            cropped = frame[y0:y0 + crop_h, x0:x0 + crop_w]
            resized = cv2.resize(cropped, (self.TARGET_W, self.TARGET_H))
            writer.write(resized)
            frame_idx += 1

        cap.release()
        writer.release()

        cmd = [
            FFMPEG, '-y', '-loglevel', 'error',
            '-i', silent_path,
            '-i', in_path,
            '-c:v', 'copy',
            '-c:a', 'aac', '-b:a', '128k',
            '-map', '0:v:0', '-map', '1:a:0?',
            '-shortest',
            out_path,
        ]
        subprocess.run(cmd, check=True)
        if os.path.exists(silent_path):
            os.remove(silent_path)

    # ------------------------------------------------------------------
    # Animated subtitles (TikTok-style word-highlight)
    # ------------------------------------------------------------------

    def _create_subtitles(self, segments, seg_start, seg_end, size, opts=None):
        w, h = size
        words = self._collect_words(segments, seg_start, seg_end)
        if not words:
            return VideoClip(lambda t: np.zeros((h, w, 3), dtype=np.uint8), duration=seg_end - seg_start)

        for wd in words:
            wd['start'] -= seg_start
            wd['end'] -= seg_start

        lines = self._group_lines(words, w)
        dur = seg_end - seg_start
        font_path = self._font_path()

        fs = opts.get('font_size', self.TARGET_W // 25)
        fs = max(24, min(64, fs))
        ly = int(h * opts.get('position_y', 0.82))
        highlight_color = opts.get('highlight_color', '#FFD700')
        bg_opacity = opts.get('bg_opacity', 160)

        def _color_frame(t):
            img = Image.new('RGB', (w, h), (0, 0, 0))
            draw = ImageDraw.Draw(img)
            line = self._active_line(lines, t)
            if not line:
                return np.array(img, dtype=np.uint8)
            cur = self._current_word(line, t)
            font = ImageFont.truetype(font_path, fs)
            bold = ImageFont.truetype(font_path, fs + 4)
            full = ' '.join(wd['word'] for wd in line)
            tw = draw.textlength(full, font=font)
            lh = fs + 10
            lx = (w - tw) // 2
            pad = 20
            overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            od.rounded_rectangle(
                [max(0, lx - pad), ly - 5, min(w, lx + tw + pad), ly + lh + 5],
                radius=8, fill=(0, 0, 0, bg_opacity),
            )
            img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
            draw = ImageDraw.Draw(img)
            x = lx
            for wd in line:
                wt = wd['word']
                ww = draw.textlength(wt + ' ', font=font)
                if wd is cur:
                    draw.text((x, ly - 2), wt, fill=highlight_color, font=bold)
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
            font = ImageFont.truetype(font_path, fs)
            bold = ImageFont.truetype(font_path, fs + 4)
            full = ' '.join(wd['word'] for wd in line)
            tw = md.textlength(full, font=font)
            lh = fs + 10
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
        for ch in '<>:"/\\|?* ':
            name = name.replace(ch, '_')
        return name[:100]

    def _progress(self, pct, msg):
        if self.pc:
            self.pc(msg, pct)
