"""Native window hosts for the local checker UI."""
import ctypes as C
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
TITLE = 'Dirty Audio Release Checker'
APP_ID = b'dirty-audio-release-checker'


def linux_window(url, stopped):
    pointer = C.c_void_p
    gtk = C.CDLL('libgtk-3.so.0')
    try:
        webkit = C.CDLL('libwebkit2gtk-4.1.so.0')
    except OSError:
        webkit = C.CDLL('libwebkit2gtk-4.0.so.37')
    gtk.g_set_prgname(APP_ID)
    gtk.g_set_application_name(TITLE.encode())
    if not gtk.gtk_init_check(None, None):
        raise RuntimeError('Could not connect to the desktop display.')
    gtk.gtk_window_new.restype = pointer
    window = pointer(gtk.gtk_window_new(0))
    gtk.gtk_window_set_title(window, TITLE.encode())
    gtk.gtk_window_set_wmclass(window, APP_ID, APP_ID)
    gtk.gtk_window_set_default_size(window, 1180, 840)
    if not gtk.gtk_window_set_icon_from_file(window, os.fsencode(ROOT/'Jessica.png'), None):
        raise RuntimeError('Unable to load Jessica.png')
    webkit.webkit_web_view_new.restype = pointer
    view = pointer(webkit.webkit_web_view_new())
    gtk.gtk_container_add(window, view)

    @C.CFUNCTYPE(None, pointer, pointer)
    def on_destroy(widget, data):
        gtk.gtk_main_quit()

    @C.CFUNCTYPE(C.c_int, pointer)
    def check_exit(data):
        if stopped.is_set():
            gtk.gtk_widget_destroy(window)
            return 0
        return 1

    gtk.g_signal_connect_data(window, b'destroy', on_destroy, None, None, 0)
    gtk.g_timeout_add(150, check_exit, None)
    gtk.gtk_widget_show_all(window)
    webkit.webkit_web_view_load_uri(view, url.encode())
    gtk.gtk_window_present(window)
    gtk.gtk_main()


def windows_window(url, stopped):
    import webviewpy
    user = C.windll.user32
    C.windll.shell32.SetCurrentProcessExplicitAppUserModelID('JessicaDirt.DirtyAudioReleaseChecker')
    view = webviewpy.Webview()
    try:
        view.set_title(TITLE)
        view.set_size(1180, 840)
        hwnd = C.c_void_p(view.get_window())
        user.LoadImageW.restype = C.c_void_p
        for large, metric in [(0, 49), (1, 11)]:
            size = user.GetSystemMetrics(metric)
            icon = user.LoadImageW(None, str(ROOT/'Jessica.ico'), 1, size, size, 16)
            if icon:
                user.SendMessageW(hwnd, 0x80, large, C.c_void_p(icon))
        view.navigate(url)
        # The HTTP worker signals Quit. Dispatch WM_CLOSE on the UI thread.
        import threading
        def close_on_quit():
            stopped.wait()
            user.PostMessageW(hwnd, 0x10, 0, 0)
        threading.Thread(target=close_on_quit, daemon=True).start()
        view.run()
    finally:
        view.destroy()


def show(url, stopped):
    if sys.platform == 'win32':
        windows_window(url, stopped)
    else:
        linux_window(url, stopped)
