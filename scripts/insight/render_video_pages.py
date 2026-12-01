#!/usr/bin/env python3
"""Render a long post as 2-4 separate 16:9 X-official video frames."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

from render_article_card import draw_verified_badge, draw_x_logo, find_fonts, load_font, wrap_cjk_text
from render_long_card import avatar_image

BG = (237, 240, 242)
PAPER = (255, 255, 255)
INK = (15, 20, 25)
MUTED = (83, 100, 113)
LINE = (239, 243, 244)


def line_items(draw, text: str, font, width: int) -> list[str]:
    items: list[str] = []
    for paragraph in str(text).split("\n"):
        if paragraph.strip():
            items.extend(wrap_cjk_text(draw, paragraph, font, width))
        else:
            items.append("")
    return items


def choose_layout(text: str, media_paths: list[str], body_w: int, body_h: int):
    scratch = ImageDraw.Draw(Image.new("RGB", (100, 100), "white"))
    media_h = 0
    for file_path in media_paths:
        try:
            photo = Image.open(file_path)
            ratio = photo.width / max(1, photo.height)
            media_h += min(int(body_w / ratio), 420) + 20
        except Exception:
            pass
    for pages in (2, 3, 4):
        for size in (40, 36, 32):
            line_h = int(size * 1.55)
            font = load_font(find_fonts()[2], size)
            lines = line_items(scratch, text, font, body_w)
            capacity = max(1, (body_h - 20) // line_h)
            last_capacity = max(1, capacity - math.ceil(media_h / line_h))
            if len(lines) <= capacity * (pages - 1) + last_capacity:
                return pages, size, line_h, lines, capacity, last_capacity
    for pages in (2, 3, 4):
        for size in (28, 24, 20):
            line_h = int(size * 1.55)
            font = load_font(find_fonts()[2], size)
            lines = line_items(scratch, text, font, body_w)
            capacity = max(1, (body_h - 20) // line_h)
            last_capacity = max(1, capacity - math.ceil(media_h / line_h))
            if len(lines) <= capacity * (pages - 1) + last_capacity:
                return pages, size, line_h, lines, capacity, last_capacity
    size = 18
    line_h = int(size * 1.55)
    font = load_font(find_fonts()[2], size)
    lines = line_items(scratch, text, font, body_w)
    capacity = max(1, (body_h - 20) // line_h)
    return 4, size, line_h, lines, capacity, max(1, capacity - math.ceil(media_h / line_h))


def split_lines(lines: list[str], pages: int, capacity: int, last_capacity: int) -> list[list[str]]:
    total = len(lines)
    if total <= 0:
        return [[] for _ in range(pages)]
    if last_capacity < capacity:
        last_take = min(last_capacity, max(0, total - capacity * (pages - 1)))
        if last_take <= 0:
            last_take = min(last_capacity, math.ceil(total / pages))
    else:
        last_take = math.ceil(total / pages)
    remaining = total - last_take
    first_take = math.ceil(remaining / max(1, pages - 1)) if pages > 1 else remaining
    chunks: list[list[str]] = []
    cursor = 0
    for index in range(pages):
        take = last_take if index == pages - 1 else min(first_take, capacity)
        chunks.append(lines[cursor : cursor + take])
        cursor += take
    if cursor < total:
        chunks[-1].extend(lines[cursor:])
    return chunks


def render_video_pages(data: dict, output_path: Path, *, width: int = 1920, height: int = 1080, scale: int = 1) -> dict:
    scale = max(1, min(3, int(scale)))
    W, H = width * scale, height * scale
    margin = int(48 * scale)
    card_x, card_y = margin, margin
    card_w, card_h = W - margin * 2, H - margin * 2
    body_x = card_x + int(48 * scale)
    body_w = card_w - int(96 * scale)
    body_y = card_y + int(162 * scale)
    footer_y = H - margin - int(64 * scale)
    body_h = footer_y - body_y - int(20 * scale)

    media_paths = [str(item) for item in data.get("media", []) if item and Path(str(item)).exists()]
    pages, body_size, line_h, lines, capacity, last_capacity = choose_layout(str(data.get("text", "")).strip(), media_paths, body_w, body_h)
    chunks = split_lines(lines, pages, capacity, last_capacity)

    latin_regular, latin_bold, cjk_regular = find_fonts()
    body_font = load_font(cjk_regular, body_size * scale)
    name_font = load_font(cjk_regular if any("\u3400" <= c <= "\u9fff" for c in str(data.get("author", ""))) else latin_bold, int(32 * scale))
    handle_font = load_font(cjk_regular, int(24 * scale))
    date_font = load_font(cjk_regular, int(22 * scale))
    label_font = load_font(cjk_regular, int(20 * scale))

    base = output_path.with_suffix("") if output_path.suffix.lower() == ".png" else output_path
    files: list[str] = []
    for page_index, chunk in enumerate(chunks):
        image = Image.new("RGB", (W, H), BG)
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((card_x, card_y, card_x + card_w, card_y + card_h), radius=int(24 * scale), fill=PAPER)
        avatar = avatar_image(data.get("avatar"), str(data.get("author", "")), int(80 * scale), name_font, scale)
        image.paste(avatar, (body_x, card_y + int(48 * scale)), avatar)
        name_x = body_x + int(100 * scale)
        draw.text((name_x, card_y + int(56 * scale)), str(data.get("author", "")), font=name_font, fill=INK)
        if data.get("verified"):
            draw_verified_badge(draw, name_x + int(draw.textlength(str(data.get("author", "")), font=name_font)) + int(8 * scale), card_y + int(60 * scale), int(24 * scale))
        draw.text((name_x, card_y + int(104 * scale)), str(data.get("handle", "")), font=handle_font, fill=MUTED)
        draw_x_logo(draw, W - margin - int(96 * scale), card_y + int(52 * scale), int(44 * scale))

        y = body_y
        for line in chunk:
            if line:
                draw.text((body_x, y), line, font=body_font, fill=INK)
            y += line_h * scale

        if page_index == pages - 1 and media_paths:
            my = y + int(8 * scale)
            remaining = footer_y - int(16 * scale) - my
            for file_path in media_paths:
                try:
                    photo = Image.open(file_path).convert("RGB")
                except Exception:
                    continue
                if remaining < int(100 * scale):
                    break
                ratio = photo.width / max(1, photo.height)
                dw = min(body_w, int(remaining * ratio), int(1200 * scale))
                dh = int(dw / ratio)
                if dh > remaining:
                    dh = int(remaining)
                    dw = int(dh * ratio)
                photo = photo.resize((dw, dh), Image.Resampling.LANCZOS)
                mask = Image.new("L", (dw, dh), 0)
                ImageDraw.Draw(mask).rounded_rectangle((0, 0, dw, dh), radius=int(14 * scale), fill=255)
                image.paste(photo, (body_x, my), mask)
                my += dh + int(10 * scale)
                remaining = footer_y - int(16 * scale) - my

        date_text = str(data.get("date_display", "")).strip()
        date_bbox = draw.textbbox((0, 0), date_text, font=date_font)
        center_y = footer_y + (date_bbox[3] - date_bbox[1]) / 2
        draw.text((body_x, center_y), date_text, font=date_font, fill=MUTED, anchor="lm")
        if data.get("timezone_label"):
            tz = str(data["timezone_label"])
            date_w = draw.textlength(date_text, font=date_font)
            pill_x = body_x + int(date_w) + int(14 * scale)
            pill_w = int(draw.textlength(tz, font=date_font)) + int(16 * scale)
            draw.rounded_rectangle((pill_x, center_y - int(12 * scale), pill_x + pill_w, center_y + int(12 * scale)), radius=int(7 * scale), outline=(207, 217, 222), width=max(1, int(scale)))
            draw.text((pill_x + int(8 * scale), center_y), tz, font=date_font, fill=MUTED, anchor="lm")
        label = str(data.get("translation_label", "AI 翻译"))
        draw.text((W - margin - int(48 * scale) - draw.textlength(label, font=label_font), center_y), label, font=label_font, fill=MUTED, anchor="lm")

        page_path = Path(f"{base}-{page_index + 1:02d}.png")
        page_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(page_path, format="PNG", optimize=True)
        files.append(str(page_path))

    return {"files": files, "out": files[0] if files else "", "width": W, "height": H, "pages": pages, "body_size": body_size, "layout": "video-16x9"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--scale", type=int, default=1)
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    print(json.dumps(render_video_pages(data, args.output, width=args.width, height=args.height, scale=args.scale), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
