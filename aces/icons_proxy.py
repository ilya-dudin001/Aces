"""Ленивая обёртка над gfx.icons (избегаем циклических импортов)."""


def get(name, scale=1):
    from .gfx import icons
    return icons.get(name, scale)
