"""Offline per-user desktop installation using the bundled interpreter."""
import os
from pathlib import Path
import shutil
import tempfile

source = Path(__file__).resolve().parent
data = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')
if not data.is_absolute():
    data = Path.home()/'.local/share'
name = 'dirty-audio-release-checker'
target = data/name
desktop = data/'applications'/(name+'.desktop')
marker = 'X-DirtyAudioChecker-Managed=true'


def entry():
    launcher = str(target/'Start Linux.sh')
    for char in ('\\', '"', '$', '`'):
        launcher = launcher.replace(char, '\\'+char)
    launcher = launcher.replace('\\', '\\\\').replace('%', '%%')
    icon = str(target/'Jessica.png').replace('\\', '\\\\')
    return f"""[Desktop Entry]
Type=Application
Name=Dirty Audio Release Checker
Comment=Inspect waveforms, loudness and stereo balance offline
Exec="{launcher}"
Icon={icon}
Terminal=false
StartupWMClass=dirty-audio-release-checker
Categories=AudioVideo;Audio;
Keywords=Audio;WAV;FLAC;MP3;Spectrum;Loudness;
{marker}
"""


def install():
    if target.is_symlink() or desktop.is_symlink():
        raise ValueError('The installation path is a symbolic link.')
    if target.exists() and not (target/'.managed').is_file():
        raise ValueError(f'An unrelated folder exists at {target}')
    if desktop.exists() and marker not in desktop.read_text().splitlines():
        raise ValueError(f'An unrelated shortcut exists at {desktop}')
    desktop.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=data) as work:
        stage = Path(work)/'new'
        backup = Path(work)/'old'
        stage.mkdir()
        for filename in ('Start Linux.sh', 'Uninstall Linux.sh', 'Jessica.png',
                         'desktop.py', 'app.py', 'portable.py', 'index.html', 'LICENSE', 'README.md'):
            shutil.copy2(source/filename, stage/filename)
        shutil.copytree(source/'runtime', stage/'runtime')
        for path in [*stage.glob('*.sh'), stage/'runtime/bin/python3.12',
                     *stage.glob('runtime/packages/imageio_ffmpeg/binaries/ffmpeg-*')]:
            path.chmod(0o755)
        (stage/'.managed').touch()
        shortcut = Path(work)/'shortcut'
        shortcut.write_text(entry())
        if target.exists():
            target.rename(backup)
        try:
            stage.rename(target)
            shortcut.replace(desktop)
        except OSError:
            if target.exists() and not stage.exists():
                target.rename(stage)
            if backup.exists():
                backup.rename(target)
            raise


if __name__ == '__main__':
    try:
        install()
    except (OSError, ValueError) as error:
        raise SystemExit(f'Installation failed. {error}')
    print('Installed. Open Dirty Audio Release Checker from your applications menu.')
