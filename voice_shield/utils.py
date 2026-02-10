import os
import shutil
from typing import Optional


def ensure_ffmpeg() -> bool:
    if shutil.which('ffmpeg'):
        return True
    try:
        import imageio_ffmpeg

        ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        ffmpeg_dir = os.path.dirname(ffmpeg_path)
        os.environ['PATH'] = ffmpeg_dir + os.pathsep + os.environ.get('PATH', '')
        return True
    except Exception:
        return False
