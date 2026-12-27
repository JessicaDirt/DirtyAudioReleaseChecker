# Dirty Audio Release Checker

Check a mix before release. Drop in a mono or stereo WAV, FLAC or MP3 to hear a passage, compare its frequency balance with the whole track, and find silence or possible clipping. Everything runs locally. Your source file stays untouched.

[**Windows installer**](https://github.com/JessicaDirt/DirtyAudioReleaseChecker/releases/latest) · [**Linux and Windows portable downloads**](https://github.com/JessicaDirt/DirtyAudioReleaseChecker/releases/tag/v0.1.4)

![Waveform, spectrum comparison and loudness history of a 24-second stereo synth demo](docs/overview.png)

### A/B listening

Drop two songs together, select two with **Open audio**, or load your first song and use **+ Load B**. Click **Play** and press **Space** to switch at the same timestamp. The highlighted button names the audible track. Clicking either song also switches tracks. Switching while paused keeps the playhead still.

Both tracks start at zero and use their original levels. The shared player stops at the shorter song’s end. **Remove B** restores full-length A playback. Use aligned exports for a mix/master comparison. The separate **Use as reference** control saves numbers for comparing measurements.

### What changed in that section?

Drag across the waveform to compare the **amber selection** with the **mint full track**. In this synthetic demo the strongest frequency shifts from 111 Hz to 879 Hz after the break. The app averages channel power so opposite-phase stereo stays visible. Use **Play selection** and **Mono check** to hear the difference.

### Find the peaks

Choose a flagged region below the charts and click **Zoom to selection**. This view shows 100 milliseconds around a true peak above 0 dBTP. Listen before deciding whether to adjust the mix. The meters report integrated LUFS, loudness range and maximum true peak without prescribing a loudness target.

![Zoomed waveform and spectrum for the flagged region at 4.00–4.10 seconds](docs/peak.png)

## Linux installer

Download the [Linux x64 setup ZIP](https://github.com/JessicaDirt/DirtyAudioReleaseChecker/releases/download/v0.1.4/DirtyAudioChecker-Linux-x64.zip), extract it, then double-click **Install Linux.sh** and choose **Run**. If needed, enable executable permissions in Properties first. Search your applications menu for **Dirty Audio Release Checker** with Jessica’s headphone icon. You can delete the extracted copy afterward.

Setup works offline for your user and installs under `~/.local/share/dirty-audio-release-checker` (or your XDG data directory). To update, quit the app and run the new installer. To remove it, quit and run **Uninstall Linux.sh** from the extracted or installed folder. The portable **Start Linux.sh** option is also included.

## Windows installer

Open [Releases](https://github.com/JessicaDirt/DirtyAudioReleaseChecker/releases/latest) and download **DirtyAudioChecker-Setup-x64.msi**. Double-click the MSI, then open **Dirty Audio Release Checker** from Start. The desktop window uses Microsoft Edge WebView2 Runtime. Click **Quit app** before uninstalling from Windows Settings → Apps.

The installer is unsigned. Windows may show a security prompt. Installation, WAV and FLAC analysis, shutdown and removal were tested offline under Wine 9 with Linux Chrome. Version 0.1.0 was installed and used on Windows. For 0.1.4 the Start menu shortcut, desktop window, audio playback and taskbar icon still need native Windows verification.

## Portable ZIPs

[Portable downloads are available in v0.1.4](https://github.com/JessicaDirt/DirtyAudioReleaseChecker/releases/tag/v0.1.4).

1. Copy the ZIP for your operating system to the computer, including by USB if offline. Use Extract All or Extract Here into a **new folder**. Keep the runtime folder next to the launcher.
2. **Windows x64** — double-click **Start Windows.cmd**. No commands are needed.
3. **Linux x86-64** — double-click **Start Linux.sh** and choose Run. If it opens as text, use Properties → Permissions → Allow executing file as program, then right-click → Run as a Program. Use a local drive that allows programs to run.
4. Close the desktop window or click **Quit app**. In browser mode use **Quit app** before closing the tab.

The player streams decoded samples from the local checker for continuous playback. The Linux window uses system GTK 3 and WebKitGTK 4.1 or 4.0. Windows uses Edge WebView2. If the desktop runtime is missing, the launcher can offer browser mode. No separate Python, FFmpeg, pip, administrator privileges, or internet connection needed. The package runs in place. Move the whole folder when stopped or delete it to uninstall. Use the same launcher after moving. Linux requires glibc, not Alpine/musl. ARM and 32-bit systems aren't supported. If a start fails, check that extraction completed and the files are allowed to run.

### Inspect

The app opens a dedicated window backed by a local server on 127.0.0.1. Each window can hold two decoded tracks. Drop a WAV or FLAC. Drag across the waveform to compare the amber selection with the green track. Zoom to selection and drag again for detail. Full view restores the entire time axis. Click to seek. Choose an inspection region below the charts to select it. Play selection stops approximately at its end. Pause releases the audio device. On Linux with pacat and pactl, the desktop **Output** menu lets you select headphones or speakers directly, follow the system default, or use Web audio. Reopen the app to refresh the device list. Direct playback uses the source rate and reopens the stream when switching between different sample rates. Without those commands the player uses Web audio. Measurements use the original sample rate. Mono check averages stereo for listening only.

Quit app stops the server and removes temporary files. Allow disk space for a local copy and decoded float PCM (4 bytes per channel per sample). Forced shutdown can leave temporary data behind. Analysis runs offline and never writes to the original.

### Check a mix against a master

Open your original, click **Use as reference**, then drop in the mix or master. The comparison shows current minus reference. Positive LU means louder. Band changes of at least 0.5 dB show shifts in the share of total band power. Tail changes compare the time after the last sound above threshold. A shorter tail can also reflect a change in level or fade. **Replace reference** moves the comparison forward. Only summary values and a filename are retained in the tab. Clear the reference or reload to forget it.

MP3 previews carry a **Lossy source** warning, including in saved references. Check the lossless original for release decisions.

- **Trim** uses the first and last samples above −50 dBFS in either channel. Suggested times keep up to half a second after the last sound. Listen for quiet fades before trimming in your editor.
- **Stereo** uses whole-track L/R Pearson correlation. At 0.95 and above the channels are very similar. Negative values suggest possible cancellation. Try Mono check. Positive balance values mean the left RMS is louder. Differences within 0.5 dB display as balanced.
- **Band balance** sums the existing FFT bins from 20–60, 60–250, 250–500, 500–2000, 2000–6000 and 6000–20000 Hz. Values are dB relative to their combined power. Wider bands collect more energy. Missing bands show a dash. Comparison skips negligible bands below −60 dB in both tracks and unequal sample rates where either lacks 20 kHz coverage.
- **Loudest and quietest** select complete, non-overlapping 10-second blocks ranked by combined RMS. Shorter remainders are ignored. Two blocks are needed. A full silent block can still rank quietest.
- **Crest** is sample peak minus whole-track RMS in dB. The labels describe peak contrast, which silence can increase. Check DC offset appears only when the mean of a channel reaches 1% of full scale in either direction.

### Reading the charts

Waveform shows extremes across channels, clipped visually at ±1. Spectrum averages linear FFT power across channels and time before conversion to dB. Non-overlapping Hann frames with an end-aligned last frame, short regions zero-padded. Peak excludes DC. Very short selections have limited frequency resolution. FFmpeg EBU R128 reports track loudness and maximum true peak to 0.1 dB. Below gate includes clips too short for a 400 ms block. LRA is hidden below 3 seconds or below gate and is less useful for short clips. Silence uses 100 ms blocks. Near-full-scale samples and positive rounded true peaks are inspection hints, not proof of clipping. No loudness target is applied.

## Run from source

Use 64-bit Python 3.12 in a virtual environment. Install the dependencies once, then start the app.

```sh
python -m pip install -r requirements.txt
python app.py
```

### Optional regression test

For developers only, use a separate Python environment with requirements.txt and Google Chrome installed. Use that Python to run -m pip install playwright and then check.py. It starts app.py --no-browser, opens headless Chrome, and checks synthetic audio, selection, zoom, playback timing, decode recovery and source hashes. Linux tested. Windows unverified.

### Included software and rebuild inputs

Portable CPython 3.12.10, NumPy 1.26.4, imageio-ffmpeg 0.6.0 with FFmpeg 7.0.2 (Linux) or 7.1 (Windows). License notices are in runtime and the package dist-info folders. FFmpeg is a separate executable. See https://ffmpeg.org/ and https://github.com/imageio/imageio-ffmpeg for sources and builds.

For a developer rebuild with bundle.py, add webviewpy 1.5.1 (MIT) from PyPI to kits/windows and supply kits/python.zip (python.org python-3.12.10-embed-amd64.zip), kits/python.tar.gz (Astral python-build-standalone release 20250409, CPython 3.12.10 x86_64-unknown-linux-gnu install_only_stripped), and the matching x64 PyPI wheels for both packages in kits/linux and kits/windows. This is unnecessary for normal use.

For the MSI, run bundle.py first and extract its Windows ZIP in a clean build folder. Run make_msi.py there with Python 3 and wixl on PATH. It packages the entire DirtyAudioChecker subdirectory.

## License

The original application code, tests and build scripts are available under the [MIT License](LICENSE). Jessica Dirt character artwork, including Jessica.ico and Jessica.png, and project branding are excluded from that license. To build with your own branding, replace Jessica.ico before packaging. Third-party software retains its respective licenses.
