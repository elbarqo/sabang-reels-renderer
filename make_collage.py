"""Build the Sabang War Memory feed cover from the ordered Telegram album."""
import json
import sys
import urllib.request
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, ImageOps

WIDTH, HEIGHT = 1080, 1350
PAPER = "#f4f1e9"
INK = "#202a28"
ACCENT = "#84603b"
TEMPLATE = "https://drive.google.com/uc?export=download&id=10qmOVChIqW9CHSfBJXrnQX5U9v-Cb4hf"
FONT_DIR = "/usr/share/fonts/truetype/dejavu"


def download_image(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        with Image.open(BytesIO(response.read())) as source:
            return ImageOps.exif_transpose(source).copy()


def editorial_area(overlay):
    # Leave the original header and sponsor footer visible.
    alpha = overlay.getchannel("A").crop((50, 0, WIDTH - 50, HEIGHT))
    rows = alpha.resize((1, HEIGHT), Image.Resampling.BOX)
    clear = [y for y in range(HEIGHT) if rows.getpixel((0, y)) <= 64]
    longest = (0, 0)
    start = previous = -2
    for y in clear:
        if y != previous + 1:
            start = y
        if y + 1 - start > longest[1] - longest[0]:
            longest = (start, y + 1)
        previous = y
    if longest[1] - longest[0] >= 650:
        return max(44, longest[0] + 14), min(HEIGHT - 44, longest[1] - 14)
    return 190, HEIGHT - 180


def title_layout(draw, title, max_width, max_height):
    for size in range(64, 23, -2):
        font = ImageFont.truetype(f"{FONT_DIR}/DejaVuSerif.ttf", size)
        lines = []
        for word in title.split():
            candidate = f"{lines[-1]} {word}" if lines else word
            if lines and draw.textlength(candidate, font=font) <= max_width:
                lines[-1] = candidate
            else:
                lines.append(word)
        step = round(size * 1.24)
        if (lines and len(lines) * step <= max_height
                and all(draw.textlength(line, font=font) <= max_width for line in lines)):
            return lines, font, step
    raise ValueError("Judul terlalu panjang untuk sampul; persingkat sebelum menerbitkan.")


def place_photo(canvas, photo, box):
    x, y, w, h = box
    scale_difference = (photo.width / photo.height) / (w / h)
    if 0.79 <= scale_difference <= 1.26:
        image = ImageOps.fit(photo, (w, h), Image.Resampling.LANCZOS,
                             centering=(0.5, 0.42))
    else:
        # Preserve edge subjects and archival text in wide or tall photographs.
        image = ImageOps.contain(photo, (w, h), Image.Resampling.LANCZOS)
    canvas.paste(image, (x + (w - image.width) // 2, y + (h - image.height) // 2))


def build_cover(photos, title, overlay):
    if not photos or not title.strip():
        raise ValueError("Sampul memerlukan foto dan judul.")
    overlay = overlay.convert("RGBA").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    top, bottom = editorial_area(overlay)
    canvas = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(canvas)
    left, gap = 52, 12
    width = WIDTH - 2 * left
    lines, font, step = title_layout(draw, title, width, min(225, (bottom - top) // 3))
    title_y = bottom - len(lines) * step
    photo_bottom = title_y - 35
    photo_height = photo_bottom - top
    # One lead image; at most two details share the supporting strip.
    details = photos[1:3]
    detail_h = min(230, photo_height // 4) if details else 0
    lead_h = photo_height - (detail_h + gap if details else 0)
    place_photo(canvas, photos[0], (left, top, width, lead_h))
    for index, photo in enumerate(details):
        cell_w = (width - gap * (len(details) - 1)) // len(details)
        place_photo(canvas, photo,
                    (left + index * (cell_w + gap), top + lead_h + gap, cell_w, detail_h))
    draw.line((left, title_y - 18, left + 75, title_y - 18), fill=ACCENT, width=4)
    for index, line in enumerate(lines):
        draw.text((left, title_y + index * step), line, font=font, fill=INK, anchor="lt")
    return Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")


def main():
    run_id, urls_text, title = sys.argv[1:4]
    urls = json.loads(urls_text)
    photos = [download_image(url).convert("RGB") for url in urls[:3]]
    cover = build_cover(photos, title.strip(), download_image(TEMPLATE))
    cover.save(f"kolase_{run_id}.jpg", "JPEG", quality=94, optimize=True, subsampling=0)


if __name__ == "__main__":
    main()
