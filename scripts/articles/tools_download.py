"""Installer links for article calls to action and tool results."""
from __future__ import annotations

from html import escape

import render


def download_links(src: str, label: str, *, button: bool = False,
                   mac_event_attrs: str | None = None) -> str:
    """Keep the existing Mac link and use the shared OS classes for its Windows twin."""
    if mac_event_attrs is None:
        mac_event_attrs = f' data-ev="Download" data-ev-button="{src}"'
    mac_classes = (("btn " if button else "") + ("dl-mac" if render.WINDOWS else "")).strip()
    mac_class = f' class="{mac_classes}"' if mac_classes else ""
    mac_href = escape(render.download_url(src), quote=True)
    mac = f'<a{mac_class} href="{mac_href}"{mac_event_attrs}>{label}</a>'
    if not render.WINDOWS:
        return mac

    win_src = src + "-win"
    win_class = ("btn " if button else "") + "dl-win article-download"
    win_href = escape(render.download_url(win_src, to=render.WIN_SETUP), quote=True)
    win_label = (label.removesuffix(" for Mac") + " for Windows" if label.endswith(" for Mac")
                 else label + "<noscript> for Windows</noscript>")
    return (mac + '<noscript><style>.dl-win.article-download{display:inline-block}</style> &middot; </noscript>'
            f'<a class="{win_class}" href="{win_href}" data-ev="Download" '
            f'data-ev-button="{win_src}">{win_label}</a>')
