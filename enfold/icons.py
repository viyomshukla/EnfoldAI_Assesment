"""Simple line icons drawn for EnfoldAI (24x24 grid). No logos, no faces."""

ICONS = {
    "bank": "M3 10h18M5 10v8M9.5 10v8M14.5 10v8M19 10v8M2 21h20M12 3l9 5H3z",
    "badge": "M12 2l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V5zM12 7.5l1.3 2.7 3 .4-2.2 2 .6 3-2.7-1.5-2.7 1.5.6-3-2.2-2 3-.4z",
    "briefcase": "M3 7h18v13H3zM8 7V4h8v3M3 13h18M11 13v2h2v-2",
    "qr": "M3 3h7v7H3zM5.5 5.5h2v2h-2zM14 3h7v7h-7zM16.5 5.5h2v2h-2zM3 14h7v7H3zM5.5 16.5h2v2h-2zM14 14h3v3h-3zM18 18h3v3h-3zM14 20h2M20 14v2",
    "gift": "M3 8h18v4H3zM5 12v9h14v-9M12 8v13M12 8C10 4 6 4 6 6.5 6 8 8 8 12 8zM12 8c2-4 6-4 6-1.5C18 8 16 8 12 8",
    "bolt": "M13 2L4 14h7l-1 8 9-12h-7z",
    "package": "M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10M7.5 5l9 4",
    "chart": "M3 3v18h18M7 15l4-4 3 3 6-7M16 7h4v4",
    "app": "M7 2h10a1 1 0 011 1v18a1 1 0 01-1 1H7a1 1 0 01-1-1V3a1 1 0 011-1zM11 18.5h2M9 7h6M9 10.5h6M9 14h4",
    "phone": "M5 3h4l2 5-2.5 1.5a11 11 0 006 6L16 13l5 2v4a2 2 0 01-2 2A17 17 0 013 5a2 2 0 012-2z",
    "chat": "M4 4h16v12H9l-5 4zM8 9h8M8 12h5",
    "sms": "M4 4h16v12H9l-5 4zM8 9h8M8 12h5",
    "link": "M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1",
    "lock": "M5 11h14v10H5zM8 11V7a4 4 0 018 0v4M12 15v2",
    "clock": "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3.5 3.5",
    "money": "M7 4h10M7 8.5h10M7 4h3.5a4.5 4.5 0 010 9H7l7.5 7",
    "video": "M3 6h12v12H3zM15 10l6-3.5v11L15 14z",
    "warning": "M12 3l10 18H2zM12 10v5M12 18v.5",
    "stop": "M12 3a9 9 0 100 18 9 9 0 000-18zM5.6 5.6l12.8 12.8",
    "shield": "M12 2l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V5zM8.5 12l2.5 2.5 4.5-4.5",
    "home": "M3 11l9-8 9 8M5 10v10h14V10M10 20v-6h4v6",
    "search": "M11 4a7 7 0 100 14 7 7 0 000-14zM21 21l-5-5",
    "flag": "M5 21V4h12l-2 4 2 4H5",
    "eye": "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 100 6 3 3 0 000-6z",
    "check": "M12 3a9 9 0 100 18 9 9 0 000-18zM8 12.5l3 3 5-6",
}

ICON_NAMES = list(ICONS.keys())


def svg(name: str, size: int = 96, stroke: str = "currentColor", width: float = 2.2) -> str:
    d = ICONS.get(name, ICONS["warning"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{size}" height="{size}" '
            f'fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true"><path d="{d}"/></svg>')
