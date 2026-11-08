"""Генерирует assets/icon.ico (иконка .exe) из процедурного спрайта Spitfire."""
import io
import os
import struct
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402


def main():
    pygame.init()
    pygame.display.set_mode((8, 8))
    from aces.gfx import planes, plane_specs
    sp = planes.render(plane_specs.PLAYER["spitfire"])
    img = sp.get(0, 1)
    images = []
    for size in (16, 32, 48, 64, 128, 256):
        canvas = pygame.Surface((size, size), pygame.SRCALPHA)
        k = max(1, size // max(img.get_width(), img.get_height()))
        big = pygame.transform.scale(img, (img.get_width() * k, img.get_height() * k))
        if big.get_width() > size:
            big = pygame.transform.smoothscale(img, (size, size))
        canvas.blit(big, ((size - big.get_width()) // 2, (size - big.get_height()) // 2))
        buf = io.BytesIO()
        pygame.image.save(canvas, buf, "png")
        images.append((size, buf.getvalue()))
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    dirs = b""
    blob = b""
    for size, png in images:
        s = 0 if size >= 256 else size
        dirs += struct.pack("<BBBBHHII", s, s, 0, 0, 1, 32, len(png), offset + len(blob))
        blob += png
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "icon.ico")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(header + dirs + blob)
    print("saved", out)


if __name__ == "__main__":
    main()
