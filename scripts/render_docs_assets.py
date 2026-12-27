"""Render original documentation artwork. Optional tooling: Pillow 13; no app dependency."""
from pathlib import Path
import math
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'docs/assets'
OUT.mkdir(parents=True, exist_ok=True)
FONT = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/segoeui.ttf'
BOLD = FONT.with_name('segoeuib.ttf')


def font(size, bold=False):
    path = BOLD if bold else FONT
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default(size=size)


frames = []
nodes = [(45, 'ATLAS', 'Backend contract', '#bca7ff'), (335, 'NOVA', 'Frontend request', '#81c7df'), (625, 'PULSE', 'Dependent validation', '#8cd8b1')]
for step in range(48):
    image = Image.new('RGB', (1000, 300), '#101116')
    draw = ImageDraw.Draw(image)
    draw.text((35, 22), 'CODEFLUX  /  ONE COMPUTER. THREE COLLABORATING SIMULATIONS.', font=font(15, True), fill='#d8d6ee')
    draw.text((35, 49), 'Illustrated message flow · persistent inboxes · project-scoped context', font=font(13), fill='#8c94ad')
    for x, title, subtitle, color in nodes:
        draw.rounded_rectangle((x, 100, x + 250, 210), radius=13, fill='#1a1b25', outline='#383749', width=2)
        draw.ellipse((x + 18, 120, x + 25, 127), fill=color)
        draw.text((x + 38, 113), title, font=font(18, True), fill=color)
        draw.text((x + 18, 149), subtitle, font=font(14), fill='#c1c5d6')
        draw.text((x + 18, 177), 'SIMULATED AGENT', font=font(10), fill='#737e99')
    for start, end, y in [(295, 335, 145), (585, 625, 145)]:
        draw.line((start, y, end, y), fill='#57506f', width=2)
        draw.polygon([(end, y), (end - 6, y - 4), (end - 6, y + 4)], fill='#a297d4')
    phase = step / 48
    if phase < .4:
        x = 335 - 40 * (phase / .4)
        label = '01  Nova requests the API contract through the message bus'
        color = '#81c7df'
    elif phase < .75:
        x = 295 + 40 * ((phase - .4) / .35)
        label = '02  Atlas replies; Nova derives its request from the actual reply'
        color = '#bca7ff'
    else:
        x = 585 + 40 * ((phase - .75) / .25)
        label = '03  Results are handed off; Pulse waits for both prerequisite tasks'
        color = '#8cd8b1'
    draw.ellipse((x - 4, 141, x + 4, 149), fill=color)
    draw.rounded_rectangle((35, 237, 965, 278), radius=8, fill='#211e32')
    draw.text((52, 248), label, font=font(13), fill='#c6b9f1')
    frames.append(image)
frames[0].save(OUT / 'collaboration.gif', save_all=True, append_images=frames[1:], duration=110, loop=0, optimize=True)
print(f'Rendered {len(frames)} frames: docs/assets/collaboration.gif')
