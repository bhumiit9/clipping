"""Font lookup that works on Windows, macOS and Linux.

The scripts used to hardcode C:/Windows/Fonts. They now ask for a font by role and get the first file that exists:
Windows fonts first (so output on the original PC is unchanged), then the macOS equivalents, then free Linux fonts
(Liberation Sans is metric-compatible with Arial, so captions wrap the same way).

Override any role with an environment variable, e.g. CLIPPER_FONT_BOLD=/path/to/font.ttf.

    from fonts import font, ffmpeg_font, emoji_native_size
    font("bold")                 -> "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ffmpeg_font("bold")          -> same path escaped for a quoted ffmpeg filter option (drawtext=fontfile='...')
    ffmpeg_font("bold", backslashes=2) -> drive colon escaped twice, for an unquoted option inside a filter graph
"""
from __future__ import annotations

import os

_WIN = "C:/Windows/Fonts/"
_MAC = "/System/Library/Fonts/Supplemental/"
_MAC_USER = "/Library/Fonts/"
_LIB = "/usr/share/fonts/truetype/liberation/"
_DEJAVU = "/usr/share/fonts/truetype/dejavu/"

CANDIDATES: dict[str, list[str]] = {
    # Arial Bold: timestamps on contact sheets, subtitles
    "bold": [_WIN + "arialbd.ttf", _MAC + "Arial Bold.ttf", _MAC_USER + "Arial Bold.ttf",
             _LIB + "LiberationSans-Bold.ttf", _DEJAVU + "DejaVuSans-Bold.ttf"],
    # Arial Regular
    "regular": [_WIN + "arial.ttf", _MAC + "Arial.ttf", _MAC_USER + "Arial.ttf",
                _LIB + "LiberationSans-Regular.ttf", _DEJAVU + "DejaVuSans.ttf"],
    # Segoe UI Bold: hook text on the frames
    "ui_bold": [_WIN + "segoeuib.ttf", _MAC + "Arial Bold.ttf", "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
                _LIB + "LiberationSans-Bold.ttf", _DEJAVU + "DejaVuSans-Bold.ttf"],
    # Arial Black / Impact: heavy caption and hook text
    "black": [_WIN + "ariblk.ttf", _WIN + "impact.ttf", _WIN + "arialbd.ttf", _MAC + "Arial Black.ttf",
              _MAC + "Impact.ttf", "/usr/share/fonts/opentype/inter/Inter-Black.otf",
              "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf", _LIB + "LiberationSans-Bold.ttf",
              _DEJAVU + "DejaVuSans-Bold.ttf"],
    # colour emoji
    "emoji": [_WIN + "seguiemj.ttf", "/System/Library/Fonts/Apple Color Emoji.ttc",
              "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"],
}


def font(role: str) -> str | None:
    """Path of the first installed font for this role, or None."""
    env = os.environ.get(f"CLIPPER_FONT_{role.upper()}")
    if env and os.path.exists(env):
        return env
    return next((f for f in CANDIDATES[role] if os.path.exists(f)), None)


def ffmpeg_font(role: str, backslashes: int = 1) -> str:
    """Font path escaped for an ffmpeg filter option. Only the drive colon on Windows needs escaping."""
    path = (font(role) or "").replace("\\", "/")
    return path.replace(":", "\\" * backslashes + ":")


def emoji_native_size(path: str | None, size: int) -> int:
    """Bitmap colour-emoji fonts only load at their built-in sizes (Noto: 109 px, Apple: 160 px); draw at that size
    and scale the glyph. Segoe UI Emoji is a vector font and loads at any size."""
    if not path:
        return size
    if "Noto" in path:
        return 109
    if "Apple Color Emoji" in path:
        return 160
    return size
