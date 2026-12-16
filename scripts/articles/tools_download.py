"""Installer links for article calls to action and tool results."""
from __future__ import annotations

import render


def download_links(src: str, label: str, *, button: bool = False) -> str:
    prefix = "btn " if button else ""
    mac = render.installer_link(src, label, css=(prefix + ("dl-mac" if render.WINDOWS else "")).strip())
    if not render.WINDOWS:
        return mac
    win = render.installer_link(src + "-win", label, to=render.WIN_SETUP, css=prefix + "dl-win article-download")
    return mac + '<noscript><style>.dl-win.article-download{display:inline-block}</style> &middot; </noscript>' + win
