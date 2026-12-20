#!/bin/sh
set -eu
case "${XDG_DATA_HOME:-}" in
    /*) data=$XDG_DATA_HOME ;;
    *) data=$HOME/.local/share ;;
esac
app="$data/dirty-audio-release-checker"
entry="$data/applications/dirty-audio-release-checker.desktop"
[ -f "$app/.managed" ] && [ ! -L "$app" ] || exit 1
question="Remove Dirty Audio Release Checker and its menu shortcut? Quit the app first."
if command -v zenity >/dev/null; then
    zenity --question --text="$question" || exit 0
elif command -v xmessage >/dev/null; then
    xmessage -center -buttons Cancel:1,Remove:0 "$question" || exit 0
else
    echo "$question [y/N]"
    read -r answer
    [ "$answer" = y ] || exit 0
fi
if grep -qx 'X-DirtyAudioChecker-Managed=true' "$entry"; then
    rm -- "$entry"
fi
rm -r -- "$app"
