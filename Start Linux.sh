#!/bin/sh
cd -P -- "$(dirname -- "$0")" || exit 1
# ZIP tools sometimes discard executable bits.
chmod u+x runtime/bin/python3.12 runtime/packages/imageio_ffmpeg/binaries/ffmpeg-linux* 2>/dev/null || :
if runtime/bin/python3.12 -I -S -B portable.py "$@"; then exit 0; fi
if command -v zenity >/dev/null; then
    zenity --question --text="Window startup failed. Check GTK 3 and WebKitGTK 4.1 or 4.0. Open the checker in your browser instead?" || exit 1
    exec runtime/bin/python3.12 -I -S -B portable.py --browser
fi
msg="Dirty Audio Release Checker could not start. Check GTK 3 and WebKitGTK 4.1 or 4.0. Extract the entire Linux x86-64 ZIP into a new folder on a drive that allows running programs. See README.md."
if command -v xmessage >/dev/null; then
    xmessage -center "$msg"
else
    printf '%s\n' "$msg" >&2
fi
exit 1
