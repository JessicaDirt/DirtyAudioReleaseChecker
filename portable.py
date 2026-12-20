"""Start from the extracted bundle without consulting installed Python packages."""
import os
import runpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
packages = root / 'runtime' / 'packages'
sys.path[:0] = [str(packages), str(root)]
binary = next((packages / 'imageio_ffmpeg' / 'binaries').glob('ffmpeg-*'))
os.environ['IMAGEIO_FFMPEG_EXE'] = str(binary)
os.environ['OPENBLAS_NUM_THREADS'] = '1'
try:
    runpy.run_path(str(root / 'app.py'), run_name='__main__')
except Exception as error:
    if sys.platform != 'win32':
        raise
    import ctypes
    message = f'Window startup failed. Check Microsoft Edge WebView2 Runtime.\n{error}\n\nOpen in your browser instead?'
    if ctypes.windll.user32.MessageBoxW(None, message, 'Dirty Audio Release Checker', 36) == 6:
        sys.argv.append('--browser')
        runpy.run_path(str(root / 'app.py'), run_name='__main__')
    else:
        sys.exit(1)
