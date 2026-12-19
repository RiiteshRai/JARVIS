import ctypes                                # lets Python call Windows functions directly
import io

import mss                                   # fast screen capture
from PIL import Image                        # resize and save as JPEG

WDA_EXCLUDEFROMCAPTURE = 0x11                # Windows constant: "hide this window from screen capture"


def exclude_from_capture(root):
    # Ask Windows to keep our window out of screenshots (it stays visible to the user).
    # Returns True if Windows accepted the request, False otherwise.
    try:
        user32 = ctypes.windll.user32
        # winfo_id() is tkinter's inner window; GetParent gives the real top-level window handle
        hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
        return bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False


def capture_screen(max_width=1600):
    with mss.mss() as sct:                   # open a capture session; "with" closes it for us
        shot = sct.grab(sct.monitors[1])     # monitors[0] = all screens joined, [1] = primary screen
        # mss returns raw pixels in BGRA order; this turns them into a Pillow image
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    if img.width > max_width:                # shrink big screens: smaller upload, fewer tokens
        ratio = max_width / img.width
        img = img.resize((max_width, int(img.height * ratio)))

    buffer = io.BytesIO()                    # an in-memory file, so nothing is written to disk
    img.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()                 # the JPEG as bytes
