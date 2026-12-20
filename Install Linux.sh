#!/bin/sh
cd -P -- "$(dirname -- "$0")" || exit 1
chmod u+x runtime/bin/python3.12 2>/dev/null || :
if message=$(runtime/bin/python3.12 -I -S -B linux_setup.py 2>&1); then
    status=0
    kind=info
else
    status=1
    kind=error
fi
if [ -n "$message" ]; then
    if command -v zenity >/dev/null; then
        zenity --"$kind" --no-markup --title="Dirty Audio Release Checker" --text="$message" 2>/dev/null || echo "$message"
    elif command -v xmessage >/dev/null; then
        xmessage -center "$message"
    else
        echo "$message"
    fi
fi
exit "$status"
