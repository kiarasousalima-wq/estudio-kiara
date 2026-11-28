#!/usr/bin/env python3
"""Gera mídia local original: encerramento 1080p e toque BINGO.
Requer Python 3, Pillow, numpy e ffmpeg no PATH. Nenhum acesso à rede.
"""
from __future__ import annotations
import argparse
import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS, DURATION, SR = 1920, 1080, 30, 10, 48000
PINK, GOLD, WHITE, LILAC = '#ff70cf', '#ffe7a3', '#ffffff', '#f4ddff'


def font(size, bold=False):
    names = ([ROOT / 'ferramentas' / 'fontes' / ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'),
              Path('/usr/share/fonts/truetype/dejavu') / ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'),
              Path('C:/Windows/Fonts') / ('arialbd.ttf' if bold else 'arial.ttf')])
    for name in names:
        if name.exists():
            return ImageFont.truetype(str(name), size)
    raise RuntimeError('Instale DejaVu Sans ou coloque os TTF em ferramentas/fontes/.')


def ease(t):
    x = max(0.0, min(1.0, t))
    return 1 - (1 - x) ** 3


def text_layer(text, size, color=WHITE, bold=False, spacing=12):
    f = font(size, bold)
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    box = d.multiline_textbbox((0, 0), text, font=f, spacing=spacing)
    im = Image.new('RGBA', (box[2] + 22, box[3] - box[1] + 28))
    draw = ImageDraw.Draw(im)
    stroke = 3 if size >= 70 else 1
    draw.multiline_text((9, -box[1] + 10), text, font=f, fill='#a30069', spacing=spacing,
                        stroke_width=stroke + 2, stroke_fill='#a30069')
    draw.multiline_text((7, -box[1] + 5), text, font=f, fill=color, spacing=spacing,
                        stroke_width=stroke, stroke_fill='#b80078')
    return im


def write_wav(path, samples):
    samples = np.clip(samples, -0.97, 0.97)
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(SR)
        out.writeframes((samples * 32767).astype('<i2').tobytes())


def add_tone(mix, start, duration, midi, amp=0.12, pan=0.0, pad=False):
    n = min(int(duration * SR), len(mix) - int(start * SR))
    if n <= 0:
        return
    t = np.arange(n, dtype=np.float64) / SR
    freq = 440 * 2 ** ((midi - 69) / 12)
    if pad:
        env = np.minimum(t / 0.24, 1) * np.minimum((duration - t) / 0.55, 1)
        env = np.maximum(env, 0)
        sig = (np.sin(2 * np.pi * freq * t) + .28 * np.sin(2 * np.pi * freq * 2.003 * t)) * env
    else:
        env = (1 - np.exp(-t * 180)) * np.exp(-t * 3.4)
        sig = (np.sin(2 * np.pi * freq * t) + .30 * np.sin(2 * np.pi * freq * 2 * t)
               + .08 * np.sin(2 * np.pi * freq * 3 * t)) * env
    sig *= amp
    # Equal-power panning and quiet delayed reflections create a gentle stereo field.
    stereo = np.column_stack((sig * math.sqrt((1 - pan) / 2), sig * math.sqrt((1 + pan) / 2)))
    begin = int(start * SR)
    mix[begin:begin + n] += stereo
    for delay, gain in [(0.13, .15), (0.27, .08)]:
        b = begin + int(delay * SR)
        length = min(n, len(mix) - b)
        if length > 0:
            mix[b:b + length] += stereo[:length, ::-1] * gain


def make_audio(outro_path, bingo_path):
    mix = np.zeros((SR * DURATION, 2), np.float64)
    # Composição própria: quatro acordes, arpejos de timbre sintetizado e resolução.
    chords = [(57, 61, 64, 69), (54, 57, 61, 66), (50, 54, 57, 62), (52, 56, 59, 64)]
    for c, chord in enumerate(chords):
        onset = .28 + c * 1.8
        for note in chord:
            add_tone(mix, onset, 2.7, note, .075, (note % 3 - 1) * .35, pad=True)
        for k in range(6):
            add_tone(mix, onset + k * .3, 1.2, chord[k % 4] + 12, .16, (k % 3 - 1) * .45)
        add_tone(mix, onset, 1.4, chord[0] - 12, .17)
    for k, note in enumerate([69, 73, 76, 81]):
        add_tone(mix, 7.65 + k * .14, 2.0, note, .13, (k - 1.5) * .3)
    for note in [57, 61, 64, 69]:
        add_tone(mix, 7.64, 2.36, note, .085, 0, pad=True)
    fade = np.minimum(np.arange(len(mix)) / (SR * .18), 1)
    fade *= np.minimum((len(mix) - np.arange(len(mix))) / (SR * .85), 1)
    mix *= fade[:, None]
    mix *= .76 / max(float(np.abs(mix).max()), 1e-9)
    write_wav(outro_path, mix)
    bingo = np.zeros((int(SR * 1.6), 2), np.float64)
    for k, note in enumerate([76, 80, 83, 88]):
        add_tone(bingo, k * .115, 1.2, note, .25, (k - 1.5) * .20)
    bingo *= np.minimum((len(bingo) - np.arange(len(bingo))) / (SR * .25), 1)[:, None]
    bingo *= .72 / max(float(np.abs(bingo).max()), 1e-9)
    write_wav(bingo_path, bingo)


def build_scene():
    yy, xx = np.mgrid[0:H, 0:W]
    base = np.zeros((H, W, 3), np.float64)
    base[:] = [237, 27, 164]
    for cx, cy, radius, rgb in [(1770, 580, 920, (18, 85, 43)),
                                 (50, 1100, 790, (12, 44, 29)),
                                 (1020, -190, 710, (10, 27, 19))]:
        glow = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / radius ** 2)
        base += glow[:, :, None] * np.array(rgb)[None, None, :]
    background = Image.fromarray(np.uint8(np.clip(base, 0, 255))).convert('RGBA')
    layers = {
        'brand': text_layer('PALPITES HOJE DA KIARA', 34, GOLD, True),
        'live': text_layer('LIVE', 96, WHITE, True),
        'closed': text_layer('ENCERRADA', 152, WHITE, True),
        'thanks': text_layer('OBRIGADA POR PARTICIPAR!', 52, WHITE, True, 7),
        'footer': text_layer('ATÉ A PRÓXIMA LIVE', 24, LILAC, True),
        'tag': text_layer('COM CARINHO, KIARA', 22, GOLD, True),
    }
    rng = np.random.default_rng(420)
    particles = [(rng.uniform(70, W - 70), rng.uniform(60, H - 50), rng.uniform(1.5, 4),
                  rng.uniform(.5, 1.4), rng.uniform(0, 2 * np.pi)) for _ in range(55)]
    return background, layers, particles


def frame(t, scene):
    background, layers, particles = scene
    im = background.copy()
    draw = ImageDraw.Draw(im)
    # Delicate drifting curves behind the text, plus a gold closing frame.
    for i in range(5):
        shift = 13 * math.sin(t * .45 + i * .6)
        draw.arc((760 + i * 45 + shift, -310 + i * 23, 2350 + shift, 1320 - i * 20),
                 35, 310, fill=(255, 184, 235, 45 + i * 7), width=2)
    frame_alpha = int(180 * ease(t / 1.2))
    draw.rounded_rectangle((48, 48, W - 48, H - 48), radius=26, outline=(255, 231, 163, frame_alpha), width=2)
    draw.line((83, 83, 220 + 130 * ease(t / 1.5), 83), fill=PINK, width=4)
    draw.line((W - 350, H - 83, W - 83, H - 83), fill=PINK, width=4)
    for x, y, r, speed, phase in particles:
        py = (y - t * 13 * speed - 65) % (H - 130) + 65
        px = x + 9 * math.sin(t * .5 + phase)
        alpha = int((.5 + .5 * math.sin(t * 1.1 + phase)) * 130 + 45)
        draw.ellipse((px-r, py-r, px+r, py+r), fill=(255, 231, 163, alpha))
    draw = ImageDraw.Draw(im)
    line_width = int(490 * ease((t - .9) / 1.2))
    draw.line((W // 2 - line_width, 650, W // 2 + line_width, 650), fill=(255, 231, 163, 210), width=2)
    # Symmetric original ornaments frame the centered typography.
    for cx in (155, W - 155):
        cy = 540 + 12 * math.sin(t * .6)
        radius = 15 + 3 * math.sin(t)
        draw.polygon([(cx, cy-radius), (cx+radius, cy), (cx, cy+radius), (cx-radius, cy)],
                     outline=GOLD, width=2)
        draw.line((cx, cy-160, cx, cy-45), fill=(244, 221, 255, 180), width=2)
        draw.line((cx, cy+45, cx, cy+160), fill=(244, 221, 255, 180), width=2)
    placements = [(name, (W - layers[name].width) // 2, y, start) for name, y, start in
                  [('brand', 172, .10), ('live', 290, .38), ('closed', 405, .53),
                   ('thanks', 721, .90), ('footer', 851, 1.25), ('tag', 952, 1.30)]]
    for name, x, y, start in placements:
        a = ease((t - start) / .95)
        layer = layers[name].copy()
        layer.putalpha(layer.getchannel('A').point(lambda p: int(p * a)))
        im.alpha_composite(layer, (x, y + int(27 * (1 - a))))
    # Short intro from and outro to the same vivid neon pink background.
    fade = min(ease(t / .35), max(0, min(1, (DURATION - t) / .55)))
    if fade < 1:
        im = Image.blend(Image.new('RGBA', (W, H), '#ed1ba4'), im, fade)
    return im.convert('RGB')


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'kiara3/static/media')
    parser.add_argument('--preview', type=Path, default=ROOT / 'kiara3/static/media/encerramento_preview.jpg')
    args = parser.parse_args()
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise SystemExit('ffmpeg não encontrado no PATH.')
    args.output.mkdir(parents=True, exist_ok=True)
    args.preview.parent.mkdir(parents=True, exist_ok=True)
    scene = build_scene()
    frame(5.2, scene).save(args.preview, quality=94)
    with tempfile.TemporaryDirectory(prefix='kiara-vinheta-') as work:
        audio = Path(work) / 'trilha.wav'
        make_audio(audio, args.output / 'bingo.wav')
        mp4 = args.output / 'encerramento.mp4'
        command = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
                   '-pixel_format', 'rgb24', '-video_size', f'{W}x{H}', '-framerate', str(FPS),
                   '-i', '-', '-i', str(audio), '-map', '0:v:0', '-map', '1:a:0',
                   '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
                   '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-t', str(DURATION), str(mp4)]
        process = subprocess.Popen(command, stdin=subprocess.PIPE)
        try:
            for index in range(FPS * DURATION):
                process.stdin.write(frame(index / FPS, scene).tobytes())
                if index % FPS == 0:
                    print(f'Renderizando {index // FPS + 1}/{DURATION}s', flush=True)
            process.stdin.close()
            if process.wait() != 0:
                raise RuntimeError('Falha ao codificar MP4.')
        finally:
            if process.poll() is None:
                process.kill()
        subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-i', str(mp4),
                        '-c:v', 'libvpx-vp9', '-b:v', '0', '-crf', '30', '-row-mt', '1',
                        '-deadline', 'good', '-cpu-used', '3', '-c:a', 'libopus', '-b:a', '160k',
                        str(args.output / 'encerramento.webm')], check=True)
    for name in ['encerramento.mp4', 'encerramento.webm', 'bingo.wav']:
        file = args.output / name
        print(f'{file}: {file.stat().st_size:,} bytes')
    print(f'Prévia: {args.preview}')


if __name__ == '__main__':
    run()
