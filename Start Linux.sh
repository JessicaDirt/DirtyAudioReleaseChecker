#!/bin/sh
cd -P -- "$(dirname -- "$0")" || exit 1
# ZIP tools sometimes discard executable bits.
chmod u+x runtime/bin/python3.12 runtime/packages/imageio_ffmpeg/binaries/ffmpeg-linux* 2>/dev/null || :
if runtime/bin/python3.12 -I -S -B portable.py; then exit 0; fi
msg="Dirty Audio Release Checker could not start. Extract the entire Linux x86-64 ZIP into a new folder on a drive that allows running programs. See README.md."
if command -v zenity >/dev/null; then
    zenity --error --text="$msg"
elif command -v xmessage >/dev/null; then
    xmessage -center "$msg"
else
    printf '%s\n' "$msg" >&2
fi
exit 1
