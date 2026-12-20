"""Build portable ZIPs from local kits. No network or system installs."""
from pathlib import Path
import tarfile, zipfile

for osname in ('linux','windows'):
    title = osname.title()
    prefix = 'DirtyAudioChecker/'
    runtime = prefix+'runtime/'
    with zipfile.ZipFile('DirtyAudioChecker-'+title+'-x64.zip','w',zipfile.ZIP_DEFLATED,compresslevel=5) as out:
        launcher = 'Start Linux.sh' if osname=='linux' else 'Start Windows.cmd'
        for file in (launcher,'desktop.py','LICENSE','Jessica.ico','app.py','index.html','portable.py','README.md','requirements.txt','check.py','bundle.py'):
            out.write(file,prefix+file)
        if osname == 'linux':
            for file in ('Install Linux.sh', 'Uninstall Linux.sh', 'linux_setup.py', 'Jessica.png'):
                out.write(file, prefix+file)
        def add(name, data, executable=False):
            entry=zipfile.ZipInfo(runtime+name)
            entry.external_attr=(0o100755 if executable else 0o100644)<<16
            out.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
        if osname=='windows':
            with zipfile.ZipFile('kits/python.zip') as py:
                for name in py.namelist():
                    add(name,py.read(name))
        else:
            with tarfile.open('kits/python.tar.gz') as py:
                for item in py:
                    name=item.name.removeprefix('python/')
                    if not item.isfile() or not name.startswith(('bin/python3.12','lib/','licenses/','share/licenses/')):
                        continue
                    if any(s in name for s in ('/site-packages/','/ensurepip/','/idlelib/','/test/','/tkinter/','/config-3.12','/tcl8','/tk8')):
                        continue
                    add(name,py.extractfile(item).read(),name=='bin/python3.12')
        wheels=sorted(Path('kits',osname).glob('*.whl'))
        assert len(wheels) == (3 if osname == 'windows' else 2)
        for path in wheels:
            with zipfile.ZipFile(path) as wheel:
                for name in wheel.namelist():
                    if name.startswith('webviewpy/platform/') and '/win32/x64/' not in name:
                        continue
                    if name.endswith('/') or '/tests/' in name or '.data/scripts/' in name:
                        continue
                    add('packages/'+name,wheel.read(name),'/binaries/ffmpeg-' in name)
