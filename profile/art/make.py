"""Builds the README's SVGs from the pictures bricks.py renders. Run: pip install fonttools pillow && python make.py

GitHub shows SVGs as images: no scripts, no web fonts. So text becomes outlines and motion is CSS.
The wall plays once. The cards further down loop, because they start before anyone scrolls to them.
"""
import base64
import io
import json
import math
import xml.etree.ElementTree as ET
from functools import cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

HERE = Path(__file__).parent
W = 1200
YELLOW, BONE, MUTED, BLACK = '#FFEC17', '#F4F1E8', '#BDB9AD', '#000'


@cache
def font(face):
    f = TTFont(HERE / f'AnekLatin-{face}.ttf')
    return f, f.getGlyphSet(), f.getBestCmap()


def width(s, size, face='Wide'):
    f, _, cmap = font(face)
    return sum(f['hmtx'][cmap[ord(c)]][0] for c in s.replace('ș', 's')) * size / f['head'].unitsPerEm


def text(s, x, y, size, fill, face='Wide', extra=''):
    f, glyphs, cmap = font(face)
    k = size / f['head'].unitsPerEm
    pen = SVGPathPen(glyphs, ntos=lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
    for c in s:
        if c == 'ș':  # the font has none: an s with a small comma below
            c, j = 's', k * .6
            left = x + f['hmtx'][cmap[ord('s')]][0] * k / 2 - f['hmtx']['comma'][0] * j / 2
            glyphs['comma'].draw(TransformPen(pen, (j, 0, 0, -j, left, y + 330 * k)))
        g = cmap[ord(c)]
        glyphs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += f['hmtx'][g][0] * k
    return f'<path fill="{fill}" d="{pen.getCommands()}" {extra}/>'


def sprites(scene, dx=0, dy=0):
    """[(tag, x, <image>)] in painting order."""
    folder, out = HERE / 'sprites' / scene, []
    for s in json.loads((folder / 'sprites.json').read_text()):
        im = Image.open(folder / s['file'])
        box = im.getbbox()
        if not box:
            continue
        buf = io.BytesIO()
        im.crop(box).save(buf, 'WEBP', quality=82, method=6)
        k = s['w'] / im.width
        x, y, w, h = s['x'] + box[0] * k + dx, s['y'] + box[1] * k + dy, (box[2] - box[0]) * k, (box[3] - box[1]) * k
        out.append((s['tag'], x, f'<image x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
                                 f'href="data:image/webp;base64,{base64.b64encode(buf.getvalue()).decode()}"/>'))
    return out


def save(name, h, bg, body, css, dur=0):
    if dur:  # a looping card opens finished, rests, then builds itself again
        css += f'g,text{{animation-delay:{4 - dur}s!important}}'
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}">'
           f'<style>{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
           f'<clipPath id="card"><rect width="{W}" height="{h}" rx="28"/></clipPath><g clip-path="url(#card)">'
           f'<rect width="{W}" height="{h}" fill="{bg}"/>{body}</g>'
           + (f'<rect x="1.5" y="1.5" width="{W - 3}" height="{h - 3}" rx="26.5" fill="none" stroke="#38362F" stroke-width="3"/>' if bg == BLACK else '') + '</svg>')
    ET.fromstring(svg)  # fails here, not on GitHub, if the markup is broken
    (HERE / f'{name}.svg').write_text(svg)
    print(f'{name}.svg {len(svg) // 1024} KB')


def drop(cls, at, dur, fall=.42, height=300):
    """A looping drop: lands at `at` seconds, stays, and fades out at the end of the loop."""
    p = lambda t: f'{t / dur * 100:.2f}%'
    return (f'.{cls}{{animation:{cls} {dur}s infinite both}}@keyframes {cls}{{'
            f'0%,{p(at - fall)}{{transform:translateY(-{height}px);opacity:0;animation-timing-function:cubic-bezier(.5,0,.9,.6)}}'
            f'{p(at - fall * .5)}{{opacity:1}}{p(at)}{{transform:none;opacity:1;animation-timing-function:ease-out}}'
            f'{p(at + .07)}{{transform:translateY(-4px);animation-timing-function:ease-in}}{p(at + .14)},{p(dur - .5)}{{transform:none;opacity:1}}'
            f'99.9%,100%{{transform:none;opacity:0}}}}')


# --- The wall: 11 seasons, 11 courses ----------------------------------------------------------------------
SEASONS = ('Velocity Vortex', 'Relic Recovery', 'Rover Ruckus', 'SKYSTONE', 'Ultimate Goal', 'Freight Frenzy', 'POWERPLAY',
           'CENTERSTAGE', 'Into the Deep', 'DECODE', 'BioBuzz')


def wall():
    beat, first = .62, .5
    body = text('FTC Team #15996', 58, 88, 30, YELLOW) + text('Focșani, Romania', 58 + width('FTC Team #15996', 30) + 22, 88, 30, MUTED)
    css = ('.b{animation:b .38s cubic-bezier(.5,0,.9,.6) both}@keyframes b{0%{transform:translateY(-240px);opacity:0}45%{opacity:1}100%{transform:none}}'
           '.s{opacity:0}@keyframes s{0%,99.9%{opacity:1}100%{opacity:0}}')
    for course, x, image in sprites('wall'):
        body += f'<g class="b" style="animation-delay:{first + course * beat + max(x, 0) / W * .42:.2f}s">{image}</g>'
    end = first + len(SEASONS) * beat + .5
    for i, game in enumerate(SEASONS):
        a = first + i * beat if i else 0
        b = first + (i + 1) * beat if i < 10 else end
        year = 2016 + i
        body += (f'<g class="s" style="animation:s {b - a:.2f}s {a:.2f}s">'
                 + text(f'{year}–{(year + 1) % 100}', 58, 166, 62, BONE) + text(game, 58, 216, 36, MUTED, 'Text') + '</g>')
    body += '<g class="t">' + text('We build our future', 58, 162, 56, BONE) + text('Brick by Brick!', 58, 224, 56, YELLOW) + '</g>'
    css += f'.t{{animation:t .5s {end:.2f}s cubic-bezier(.16,1,.3,1) both}}@keyframes t{{from{{opacity:0;transform:translateY(16px)}}}}'
    save('wall', 600, BLACK, body, css)


# --- brick-web: the apps, and what each one stands on ------------------------------------------------------
def brickweb():
    dur, css = 11, ''
    body = text('brick-', 58, 196, 70, BONE) + text('web', 58 + width('brick-', 70), 196, 70, YELLOW)
    for i, s in enumerate(('Five apps that run', 'a robotics team')):
        body += text(s, 58, 256 + i * 42, 33, BONE, 'Text')
    for tag, _, image in sprites('stack', 470, 10):
        body += f'<g class="g{tag}">{image}</g>'
        css += drop(f'g{tag}', .9 + tag * .5, dur)
    save('brick-web', 480, BLACK, body, css, dur)


# --- Quickstart: a command from code to robot; time runs left to right, stacked bricks run together ---------
def quickstart():
    dur, css = 12, ''
    body = text('Quickstart', 58, 118, 70, YELLOW)
    for i, s in enumerate(('Snap commands together.', 'The robot runs them.')):
        body += text(s, 58, 174 + i * 40, 32, BONE, 'Text')
    code = ((None, 'new SequentialCommand('), (1, '  new ParallelCommand(drive, spinUp),'), (2, '  shoot,'), (3, '  new ParallelCommand(goBack, intake)'), (None, ')'))
    land = {0: .7, 1: 1.6, 2: 3.0, 3: 4.4}
    for i, (tag, line) in enumerate(code):
        # textLength keeps the code the same width in whatever monospace font the reader has
        s = line.lstrip()
        x, y, n = 58 + (len(line) - len(s)) * 12.4, 300 + i * 34, len(s) * 12.4
        cls = f'class="c{tag}"' if tag else ''
        body += f'<text {cls} x="{x:.1f}" y="{y}" fill="{MUTED}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="20.5" font-weight="600" textLength="{n:.1f}" lengthAdjust="spacingAndGlyphs">{s}</text>'
        if tag:
            a, b = (land[tag] - .5) / dur * 100, (land[tag] + .8) / dur * 100
            css += f'.c{tag}{{animation:c{tag} {dur}s infinite}}@keyframes c{tag}{{0%,{a:.2f}%{{fill:{MUTED}}}{a + 1:.2f}%,{b:.2f}%{{fill:{YELLOW}}}{b + 3:.2f}%,100%{{fill:{MUTED}}}}}'
    seen = {}
    for n, (tag, _, image) in enumerate(sprites('commands', 486, 22)):
        k = seen[tag] = seen.get(tag, -1) + 1
        body += f'<g class="g{n}">{image}</g>'
        css += drop(f'g{n}', land[tag] + k * .35, dur)
    save('quickstart', 480, BLACK, body, css, dur)


# --- BrickDocs: a building manual, one step per course ------------------------------------------------------
def brickdocs():
    dur, css, at, body = 14, '', .8, text('BrickDocs', 58, 104, 70, BLACK)
    body += text('The building manual', 58 + width('BrickDocs', 70) + 34, 76, 29, BLACK, 'Text') + text('for a robotics team', 58 + width('BrickDocs', 70) + 34, 108, 29, BLACK, 'Text')
    steps = ('Build a robot', 'd_robot'), ('Program it', 'd_laptop'), ('Write the portfolio', 'd_book'), ('Talk to judges', 'd_talk')
    for i, (name, scene) in enumerate(steps):
        x = 58 + i * 278
        if i:
            body += f'<path d="M{x - 12} 164V446" stroke="#000" stroke-width="3" opacity=".22"/>'
        body += text(str(i + 1), x + 4, 206, 58, BLACK) + text(name, x + 4, 440, 26, BLACK, 'Text')
        last = None
        for n, (tag, _, image) in enumerate(sprites(scene, x - 2, 152)):
            at += .42 if tag != last else .12
            last = tag
            body += f'<g class="g{i}{n}">{image}</g>'
            css += drop(f'g{i}{n}', at, dur, height=200)
        at += .25
    save('brickdocs', 480, YELLOW, body, css, dur)


# --- The DECODE season: the robot climbs it ----------------------------------------------------------------
def season():
    h, dur, css = 712, 13, ''
    unit, yaw, pitch = W / 43.5, math.radians(16), math.radians(14)  # the 'stairs' camera in bricks.py
    dx = 10 * math.cos(yaw) * unit
    dy = (10 * math.sin(yaw) * math.sin(pitch) + 2 * math.cos(pitch)) * unit
    body = text('DECODE', 58, 116, 70, YELLOW) + text('Our 2025–26 season', 58, 168, 33, BONE, 'Text')
    land, seen, robot = (.8, 3, 5.2, 7.4), {}, ''
    for n, (tag, _, image) in enumerate(sprites('stairs', 0, 10)):
        if tag == 'robot':
            robot = f'<g class="r">{image}</g>'
            continue
        k = seen[tag] = seen.get(tag, -1) + 1
        body += f'<g class="g{n}">{image}</g>'
        css += drop(f'g{n}', land[tag] + k * .16, dur)
    p = lambda t: f'{t / dur * 100:.2f}%'
    spot = lambda k: (-(3 - k) * dx, (3 - k) * dy)
    x, y = spot(0)
    frames = (f'0%,{p(1.1)}{{opacity:0;transform:translate({x:.1f}px,{y - 300:.1f}px);animation-timing-function:cubic-bezier(.5,0,.9,.6)}}'
              f'{p(1.3)}{{opacity:1}}{p(1.6)}{{opacity:1;transform:translate({x:.1f}px,{y:.1f}px)}}')
    for k in (1, 2, 3):
        t, (x0, y0), (x1, y1) = land[k] + .16 * k + .35, spot(k - 1), spot(k)
        frames += (f'{p(t)}{{transform:translate({x0:.1f}px,{y0:.1f}px);animation-timing-function:cubic-bezier(.2,.6,.5,1)}}'
                   f'{p(t + .32)}{{transform:translate({x0 + dx * .6:.1f}px,{y1 - 46:.1f}px);animation-timing-function:cubic-bezier(.5,0,.8,.5)}}'
                   f'{p(t + .55)}{{transform:translate({x1:.1f}px,{y1:.1f}px)}}')
    css += f'.r{{animation:r {dur}s infinite both}}@keyframes r{{{frames}{p(dur - .5)}{{opacity:1;transform:none}}99.9%,100%{{opacity:0;transform:none}}}}'
    body += robot
    facts = (('Think Award,', '2nd place'), ('Division winners,', 'then finalists'), ('Division finalists, 9–1,', 'Design Award 2nd'), ('9th of 8,368 teams', 'worldwide by OPR'))
    for i, lines in enumerate(facts):
        for j, line in enumerate(lines):
            body += text(line, 100 + i * dx, 640 + j * 30, 23.5, BONE, 'Text')
    save('season', h, BLACK, body, css, dur)


# --- Outreach ----------------------------------------------------------------------------------------------
def outreach():
    dur, css, body, at = 12, '', '', .6
    for i, (scene, name, fact) in enumerate((('field', 'Focșani Tech Challenge', '3 editions, 50+ teams'), ('van', 'BrickBot Caravan', '50+ school visits'),
                                             ('school', 'FIRST Step Into STEAM', '6 rural schools'))):
        x = 40 + i * 380
        for n, (tag, _, image) in enumerate(sprites(scene, x, 24)):
            at += .4
            body += f'<g class="g{i}{n}">{image}</g>'
            css += drop(f'g{i}{n}', at, dur, height=200)
        body += text(name, x + 18, 344, 27, YELLOW) + text(fact, x + 18, 382, 25, BONE, 'Text')
    save('outreach', 420, BLACK, body, css, dur)


if __name__ == '__main__':
    for draw in (wall, brickweb, quickstart, brickdocs, season, outreach):
        draw()
