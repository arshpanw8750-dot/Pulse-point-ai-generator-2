import os
import subprocess
import uuid
from pathlib import Path
from typing import Optional
from PIL import Image, ImageDraw, ImageFont
import time
import requests

# Configuration via environment variables
EXTERNAL_API = os.getenv("EXTERNAL_API", "false").lower() in ("1", "true", "yes")
EXTERNAL_API_URL = os.getenv("EXTERNAL_API_URL", "")
EXTERNAL_API_KEY = os.getenv("EXTERNAL_API_KEY", "")

class VideoGenerator:
    """
    VideoGenerator supports two modes:
    - External API: call a remote generative video service (if configured)
    - Local fallback: generate frames with PIL and assemble into MP4 with ffmpeg
    """

    def __init__(self):
        # Directory for temporary frames
        self.tmp_root = Path("tmp_frames")
        self.tmp_root.mkdir(exist_ok=True)

    def generate(self, prompt: str, style: str, length_seconds: int, fps: int, seed: Optional[int], out_path: str) -> str:
        if EXTERNAL_API and EXTERNAL_API_URL and EXTERNAL_API_KEY:
            return self.generate_with_external_api(prompt, style, length_seconds, fps, seed, out_path)
        else:
            return self.generate_local_fallback(prompt, style, length_seconds, fps, seed, out_path)

    def generate_with_external_api(self, prompt, style, length_seconds, fps, seed, out_path):
        """
        Example external API POST. Customize for the provider you use.
        Expects EXTERNAL_API_URL to accept JSON: {prompt, style, length_seconds, fps, seed}
        and return a streaming binary MP4 or a URL to download.
        """
        print("Calling external API:", EXTERNAL_API_URL)
        payload = {
            "prompt": prompt,
            "style": style,
            "length_seconds": length_seconds,
            "fps": fps,
            "seed": seed,
        }
        headers = {"Authorization": f"Bearer {EXTERNAL_API_KEY}"}
        resp = requests.post(EXTERNAL_API_URL, json=payload, headers=headers, stream=True, timeout=600)
        resp.raise_for_status()
        with open(out_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
        return out_path

    def generate_local_fallback(self, prompt, style, length_seconds, fps, seed, out_path):
        """
        Local fallback that creates a simple slideshow of frames with the prompt text.
        Not a real generative model — use as a development placeholder.
        Requires ffmpeg on PATH.
        """
        frame_count = max(1, int(length_seconds * fps))
        session = uuid.uuid4().hex[:8]
        frame_dir = self.tmp_root / session
        frame_dir.mkdir(parents=True, exist_ok=True)

        width, height = 768, 432
        font = None
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", 36)
        except Exception:
            font = ImageFont.load_default()

        for i in range(frame_count):
            img = Image.new("RGB", (width, height), color=(20 + i * 3 % 200, 30 + i * 5 % 200, 80 + i * 7 % 200))
            draw = ImageDraw.Draw(img)
            text = f"{prompt}\n\nstyle: {style}\nframe {i+1}/{frame_count}"
            draw.multiline_text((24, 24), text, fill=(255, 255, 255), font=font)
            frame_path = frame_dir / f"frame_{i:04d}.png"
            img.save(frame_path)

        # Use ffmpeg to convert frames to mp4 (H.264)
        # Example command: ffmpeg -y -framerate {fps} -i frame_%04d.png -c:v libx264 -pix_fmt yuv420p out.mp4
        cmd = [
            "ffmpeg",
            "-y",
            "-framerate", str(fps),
            "-i", str(frame_dir / "frame_%04d.png"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            out_path
        ]
        subprocess.run(cmd, check=True)
        # cleanup frames
        # optional: keep frames for debugging
        for f in frame_dir.iterdir():
            f.unlink()
        frame_dir.rmdir()
        return out_path