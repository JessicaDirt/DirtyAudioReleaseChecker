"""Start from the extracted bundle without consulting installed Python packages."""
import os
import runpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
packages = root / 'runtime' / 'packages'
sys.path.insert(0, str(packages))
binary = next((packages / 'imageio_ffmpeg' / 'binaries').glob('ffmpeg-*'))
os.environ['IMAGEIO_FFMPEG_EXE'] = str(binary)
os.environ['OPENBLAS_NUM_THREADS'] = '1'
runpy.run_path(str(root / 'app.py'), run_name='__main__')
