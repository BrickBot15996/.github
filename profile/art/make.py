"""Builds the README's SVGs from src/. Run: pip install fonttools && python make.py

GitHub shows SVGs as images: no scripts, no web fonts. So text becomes outlines, pictures are embedded and motion is CSS.
The look follows brick-web's apps/website/DESIGN.md. src/ comes from the website, apps.brickbot.ro and BrickDocs.
"""
import base64
import math
import random
import re
import xml.etree.ElementTree as ET
from functools import cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
W = 1200
YELLOW, SPARK, BURGUNDY, BOARD, INK, INK2, INK3 = '#FFEC17', '#FFFBD6', '#4C0414', '#121210', '#F4F1E8', '#BDB9AD', '#8E8B81'
EASE = 'cubic-bezier(.16,1,.3,1)'


@cache
def font(face):
    f = TTFont(HERE / f'AnekLatin-{face}.ttf')
    return f, f.getGlyphSet(), f.getBestCmap()


def width(s, size, face='Wide', track=0):
    f, _, cmap = font(face)
    return sum(f['hmtx'][cmap[ord(c)]][0] for c in s.replace('ș', 's')) * size / f['head'].unitsPerEm + track * len(s)


def text(s, x, y, size, fill, face='Wide', extra='', track=0):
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
        x += f['hmtx'][g][0] * k + track
    return f'<path fill="{fill}" d="{pen.getCommands()}" {extra}/>'


def picture(name, x, y, w, h, extra=''):
    """A picture from src/, cropped to fill the box."""
    data = base64.b64encode((HERE / 'src' / f'{name}.webp').read_bytes()).decode()
    return f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" href="data:image/webp;base64,{data}" {extra}/>'


def shapes(name):
    """The drawing inside one of the brand's SVGs, without its colour."""
    return ''.join(re.findall(r'<(?:path|polygon|rect|circle)[^>]*/>', (HERE / 'src' / f'{name}.svg').read_text())).replace(' class="cls-1"', '')


def save(name, h, body, css=''):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}">'
           f'<style>{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
           f'<clipPath id="card"><rect width="{W}" height="{h}" rx="28"/></clipPath>'
           f'<g clip-path="url(#card)"><rect width="{W}" height="{h}"/>{body}</g>'
           f'<rect x="1" y="1" width="{W - 2}" height="{h - 2}" rx="27" fill="none" stroke="{INK}" stroke-opacity=".16" stroke-width="2"/></svg>')
    ET.fromstring(svg)  # fails here, not on GitHub, if the markup is broken
    (HERE / f'{name}.svg').write_text(svg)
    print(f'{name}.svg {len(svg) // 1024} KB')


# --- Hero: lightning strikes the wordmark and lights up the crowd. It strikes once, then rests ----------------
def bolt(start, end, seed):
    """The website's Bolt.astro: midpoint displacement, with branches."""
    rnd = random.Random(seed).random

    def jag(a, b, sway):
        if math.dist(a, b) < 12:
            return [a, b]
        m = (a[0] + b[0]) / 2 + (rnd() - .5) * sway, (a[1] + b[1]) / 2 + (rnd() - .5) * sway * .35
        return jag(a, m, sway * .54)[:-1] + jag(m, b, sway * .54)
    d = lambda pts: 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
    main = jag(start, end, 90)
    forks = []
    for i, at in enumerate((.2, .4, .56, .74)):
        x, y = main[int(len(main) * at)]
        size = 46 + rnd() * 60
        forks.append(jag((x, y), (x + (1 if i % 2 else -1) * size * .75, y + size), size * .5))
    return d(main), ''.join(map(d, forks))


def hero():
    h, hit = 600, .95  # hit: when the lightning lands, in seconds
    k, x, y = .47, 58, 236  # the wordmark
    main, forks = bolt((430, -12), (x + 426 * k, y + 4), 6)
    line = lambda cls, d, color, w, more='': f'<path class="{cls}" pathLength="1" d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round" {more}/>'
    body = (f'<defs><g id="word">{shapes("wordmark")}</g><g id="logo">{shapes("logo")}</g>'
            f'<linearGradient id="side"><stop stop-opacity=".93"/><stop offset=".4" stop-opacity=".74"/><stop offset=".68" stop-opacity="0"/></linearGradient>'
            f'<filter id="blur" filterUnits="userSpaceOnUse" x="150" y="-60" width="420" height="420"><feGaussianBlur stdDeviation="9"/></filter></defs>'
            + picture('crowd', 0, -170, W, 802) + f'<rect width="{W}" height="{h}" fill="url(#side)"/>'
            f'<rect class="dark" width="{W}" height="{h}" opacity="0"/>'
            f'<g class="glow" filter="url(#blur)" opacity=".3">{line("m", main, YELLOW, 12)}</g>'
            + line('f', forks, YELLOW, 1.6, 'opacity=".7"') + line('m', main, YELLOW, 4) + line('m', main, SPARK, 1.6)
            + f'<g transform="translate({x} {y}) scale({k})"><use href="#word" fill="{INK}" opacity=".16"/><use class="lit" href="#word" fill="{YELLOW}"/></g>')
    body += f'<g class="say">{text("We build our future", x, 400, 40, INK)}{text("Brick by Brick!", x, 448, 40, YELLOW)}</g>'

    def tape(cls, y, tilt, fill, ink, items, secs, back):
        x, strip = 0, ''
        for item in items * 4:
            if item == 'BRICKBOT':
                strip += f'<use href="#word" transform="translate({x:.0f} -21) scale(.112)" fill="{ink}"/>'
                x += 1115 * .112 + 34
            else:
                strip += text(item, x, 0, 27, ink)
                x += width(item, 27) + 24
                if not back:
                    strip += f'<use href="#logo" transform="translate({x:.0f} -22) scale(.108)" fill="{ink}"/>'
                    x += 325 * .108 + 24
                else:
                    x += 10
        ends = (-x / 2, 0) if back else (0, -x / 2)
        nonlocal css
        css += f'.{cls}{{animation:{cls} {secs}s linear infinite}}@keyframes {cls}{{from{{transform:translateX({ends[0]:.1f}px)}}to{{transform:translateX({ends[1]:.1f}px)}}}}'
        return (f'<g transform="translate(600 {y}) rotate({tilt})"><rect x="-660" y="-26" width="1320" height="52" fill="{fill}"/>'
                f'<g transform="translate(-660 9)"><g class="{cls}">{strip}</g></g></g>')
    css = ''
    body += '<g class="tapes">' + tape('tb', 532, 2.6, BURGUNDY, YELLOW, ['BRICKBOT', '#15996'] * 3, 50, True)
    body += tape('tf', 556, -1.2, YELLOW, '#000', ['Top 10 in the world', 'FIRST Tech Challenge team', 'Focșani, Romania', '11 seasons'], 60, False) + '</g>'
    css += (f'.m,.f{{stroke-dasharray:1;animation:strike .3s {hit - .3:.2f}s cubic-bezier(.5,0,.9,.6) both}}.f{{animation-delay:{hit - .16:.2f}s}}@keyframes strike{{from{{stroke-dashoffset:1}}to{{stroke-dashoffset:0}}}}'
            f'.glow{{animation:glow 1.6s {hit - .02:.2f}s {EASE} backwards}}@keyframes glow{{from{{opacity:1}}}}'
            f'.dark{{animation:dark 1.3s {hit:.2f}s {EASE} backwards}}@keyframes dark{{from{{opacity:.86}}}}'
            f'.lit{{animation:lit .5s {hit:.2f}s {EASE} backwards}}@keyframes lit{{from{{opacity:0}}}}'
            f'.say{{animation:rise .8s {hit + .25:.2f}s {EASE} backwards}}.tapes{{animation:rise 1s {hit + .4:.2f}s {EASE} backwards}}'
            '@keyframes rise{from{opacity:0;transform:translateY(24px)}}')
    save('hero', h, body, css)


# --- brick-web: the apps themselves -------------------------------------------------------------------------
def brickweb():
    h, each = 560, 3
    apps = ('website', 'Website', 'in English and Romanian'), ('links', 'Links', 'for our social media'), ('cms', 'CMS', 'where we edit it all'), \
           ('stock', 'Stock', 'every part, on its shelf'), ('auth', 'Accounts', 'one login for the team')
    dur, n = each * len(apps), len(apps)
    x, y, w, tall = 470, 74, 880, 550
    body = f'<clipPath id="win"><rect x="{x}" y="{y}" width="{w}" height="{tall}" rx="20"/></clipPath>'
    body += text('brick-', 58, 130, 62, INK) + text('web', 58 + width('brick-', 62), 130, 62, YELLOW)
    css, screens = '', ''
    for i, (shot, name, what) in enumerate(apps):
        # painted in order: each screen fades in over the one before, and the first covers the end of the loop
        a, b = i / n * 100, (i + 1) / n * 100
        screens += picture(f'app-{shot}', x, y, w, tall, f'class="s{i}"' + (' opacity="0"' if i else ''))
        if i:
            css += f'.s{i}{{animation:s{i} {dur}s infinite}}@keyframes s{i}{{0%,{a:.2f}%{{opacity:0}}{a + 2.5:.2f}%,97.5%{{opacity:1}}100%{{opacity:0}}}}'
        ty = 212 + i * 72
        body += text(name, 78, ty, 30, INK3, extra=f'class="n{i}"') + f'<g class="w{i}" opacity="{int(i == 0)}"><rect x="58" y="{ty - 23}" width="5" height="{50}" rx="2.5" fill="{YELLOW}"/>{text(what, 78, ty + 26, 19, INK2, "Text")}</g>'
        on = lambda prop, off, lit: (f'0%{{{prop}:{lit}}}' if i == 0 else f'0%,{a:.2f}%{{{prop}:{off}}}{a + 2.5:.2f}%{{{prop}:{lit}}}') + (
            f'{b:.2f}%{{{prop}:{lit}}}' + (f'{b + 2.5:.2f}%,97.5%{{{prop}:{off}}}100%{{{prop}:{lit}}}' if i == 0 else f'{b + 2.5:.2f}%,100%{{{prop}:{off}}}' if i < n - 1 else f'100%{{{prop}:{off}}}'))
        css += f'.n{i}{{animation:n{i} {dur}s infinite}}@keyframes n{i}{{{on("fill", INK3, INK)}}}.w{i}{{animation:w{i} {dur}s infinite}}@keyframes w{i}{{{on("opacity", 0, 1)}}}'
    body += f'<g clip-path="url(#win)">{screens}</g><rect x="{x}" y="{y}" width="{w}" height="{tall}" rx="20" fill="none" stroke="{INK}" stroke-opacity=".28" stroke-width="2"/>'
    save('brick-web', h, body, css)


# --- Quickstart: the three steps every mechanism runs through, next to our robot's own mechanisms --------------
def quickstart():
    h, frames, cols, fw, fh = 560, 30, 6, 760, 739
    k = 536 / fw
    at = lambda i: f'translate({-(i % cols) * fw}px,{-(i // cols) * fh}px)'
    css = '.film{animation:film 2s step-end infinite}@keyframes film{' + ''.join(f'{i / frames * 100:.2f}%{{transform:{at(i)}}}' for i in range(frames)) + '}'
    body = (f'<g transform="translate(626 14) scale({k:.4f})"><svg width="{fw}" height="{fh}" viewBox="0 0 {fw} {fh}">'
            + picture('inside', 0, 0, fw * cols, fh * 5, 'class="film"') + '</svg></g>')
    body += text('Quickstart', 58, 130, 62, YELLOW)
    for i, s in enumerate(('Describe each mechanism once.', 'The framework runs it every loop.')):
        body += text(s, 58, 184 + i * 38, 29, INK, 'Text')
    for i, (step, what) in enumerate((('read()', 'get sensor values'), ('compute()', 'decide what to do'), ('write()', 'move the robot'))):
        y = 312 + i * 72
        a, b = i / 3 * 100, (i + 1) / 3 * 100
        body += (f'<rect x="58" y="{y - 38}" width="500" height="60" rx="12" fill="{BOARD}"/><rect class="q{i}" x="58" y="{y - 38}" width="500" height="60" rx="12" fill="{YELLOW}" opacity="0"/>'
                 + text(step, 80, y + 2, 27, INK, extra=f'class="r{i}"') + text(what, 286, y + 1, 23, INK2, 'Text', f'class="r{i}"'))
        steps = lambda prop, off, lit: (f'0%{{{prop}:{off}}}{a:.2f}%{{{prop}:{lit}}}' if i else f'0%{{{prop}:{lit}}}') + f'{b:.2f}%,100%{{{prop}:{off}}}'
        css += f'.q{i}{{animation:q{i} 3s step-end infinite}}@keyframes q{i}{{{steps("opacity", 0, 1)}}}'
        css += f'.r{i}{{animation:r{i} 3s step-end infinite}}@keyframes r{i}{{{steps("fill", INK2, "#000")}}}'
    save('quickstart', h, body, css)


# --- BrickDocs: from the sketch to the CAD model to the robot -------------------------------------------------
def brickdocs():
    h, dur, x, y, w, tall = 560, 13, 590, 22, 566, 521
    # The robot is finished when the loop starts. A picture is uncovered by moving its window one way and the picture
    # the other way, because Safari doesn't animate clip paths well.
    first, second, wipe = 34, 58, 12
    css = ''
    body = f'<clipPath id="win"><rect x="{x}" y="{y}" width="{w}" height="{tall}"/></clipPath>' + picture('robot-wire', x, y, w, tall)
    for cls, at in (('cad', first), ('real', second)):
        ease = 'animation-timing-function:cubic-bezier(.45,0,.55,1)'
        for part, sign in ((f'{cls}w', -1), (f'{cls}p', 1)):
            css += (f'.{part}{{animation:{part} {dur}s infinite}}@keyframes {part}{{0%,22%{{transform:none}}22.01%,{at}%{{transform:translateX({sign * w}px);{ease}}}'
                    f'{at + wipe}%,100%{{transform:none}}}}')
        body += f'<g class="fade"><g class="{cls}w" clip-path="url(#win)"><g class="{cls}p"><rect x="{x}" y="{y}" width="{w}" height="{tall}"/>{picture(f"robot-{cls}", x, y, w, tall)}</g></g></g>'
    css += f'.fade{{animation:fade {dur}s infinite}}@keyframes fade{{0%,17%{{opacity:1}}21.9%,22.1%{{opacity:0}}24%,100%{{opacity:1}}}}'
    # the bar follows the same ease as the uncovering edge
    bar = ''.join(f'{a}%{{opacity:1;transform:none;animation-timing-function:cubic-bezier(.45,0,.55,1)}}{a + wipe}%{{opacity:1;transform:translateX({w}px);animation-timing-function:step-end}}{a + wipe + .1}%{{opacity:0;transform:none;animation-timing-function:step-end}}' for a in (first, second))
    css += f'.bar{{animation:bar {dur}s infinite}}@keyframes bar{{0%{{opacity:0;animation-timing-function:step-end}}{bar}100%{{opacity:0}}}}'
    body += (f'<g class="bar" opacity="0"><path d="M{x} {y}V{y + tall}" stroke="{YELLOW}" stroke-width="3"/><rect x="{x - 9}" y="{y + tall / 2 - 19}" width="18" height="38" rx="7" fill="{YELLOW}"/>'
             f'<path d="M{x - 2.5} {y + tall / 2 - 8}v16M{x + 2.5} {y + tall / 2 - 8}v16" stroke="#000" stroke-width="2"/></g>')
    icon = shapes('brickdocs-icon')
    body += f'<g transform="translate(58 80) scale(.34)" stroke="{INK}">{icon}</g>' + text('BrickDocs', 124, 130, 62, INK)
    body += text('Everything', 58, 188, 30, INK) + text('BrickBot knows.', 58 + width('Everything ', 30), 188, 30, YELLOW)
    for i, course in enumerate(('Build a robot', 'Program it', 'Write the portfolio', 'Talk to judges')):
        ty = 286 + i * 62
        body += f'<path d="M58 {ty - 41}H500" stroke="{INK}" stroke-opacity=".16" stroke-width="2"/>' + text(course, 58, ty, 28, INK)
        body += f'<path d="M472 {ty - 9}h24m-10-10l10 10l-10 10" fill="none" stroke="{YELLOW}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>'
    save('brickdocs', h, body, css)


# --- DECODE: our robot in Houston, and how the season went ------------------------------------------------------
def season():
    h, x, y, w, tall = 620, 640, 44, 516, 532
    body = picture('houston', -190, -120, 1110, 742) + f'<linearGradient id="g"><stop offset=".5" stop-opacity="0"/><stop offset=".76"/></linearGradient><rect width="{W}" height="{h}" fill="url(#g)"/>'
    body += '<linearGradient id="low" x2="0" y2="1"><stop offset=".62" stop-opacity="0"/><stop offset="1" stop-opacity=".85"/></linearGradient>' + f'<rect width="{W}" height="{h}" fill="url(#low)"/>'
    body += text('DECODE', 58, 540, 62, INK) + text('Our 2025–26 season', 58, 578, 25, INK2, 'Text')
    body += f'<rect x="{x}" y="{y}" width="{w}" height="{tall}" rx="24" fill="{BOARD}"/>'
    body += text('9th', x + 34, y + 98, 84, YELLOW) + text('of 8,368 teams', x + 52 + width('9th', 84), y + 62, 28, INK) + text('worldwide, by OPR', x + 52 + width('9th', 84), y + 96, 23, INK2, 'Text')
    rows = (('Mar 2026', 'Romania Championship', 'DIVISION WINNERS, FINALIST ALLIANCE'), ('Apr 2026', 'FIRST Championship, Houston', 'DIVISION FINALISTS, DESIGN AWARD 2ND PLACE'),
            ('Jul 2026', 'FIRST Robotics Initiative', 'WINNING ALLIANCE'), ('Jul 2026', 'Bucharest Twin Cup', 'FINALIST ALLIANCE'))
    for i, (date, event, result) in enumerate(rows):
        ry = y + 134 + i * 96
        body += f'<path d="M{x + 34} {ry}H{x + w - 34}" stroke="{INK}" stroke-opacity=".16" stroke-width="2"/>'
        body += text(date, x + w - 34 - width(date, 20, 'Text'), ry + 40, 20, INK3, 'Text') + text(event, x + 34, ry + 40, 24, INK, 'Text') + text(result, x + 34, ry + 72, 21, YELLOW, 'Condensed', track=1)
    save('season', h, body)


# --- Outreach: one photo per project ------------------------------------------------------------------------------
def outreach():
    h, w, gap, x0 = 470, 348, 18, 60
    body = ''
    for i, (photo, name, fact) in enumerate((('challenge', 'Focșani Tech Challenge', '3 editions, 50+ teams'), ('caravan', 'BrickBot Caravan', '50+ school visits'), ('steam', 'FIRST Step Into STEAM', '100+ students from rural schools'))):
        x = x0 + i * (w + gap)
        body += f'<clipPath id="p{i}"><rect x="{x}" y="58" width="{w}" height="270" rx="20"/></clipPath><g clip-path="url(#p{i})">{picture(photo, x, 58, w, 270)}</g>'
        body += text(name, x + 2, 374, 25, INK) + text(fact, x + 2, 408, 22, INK2, 'Text')
    save('outreach', h, body)


if __name__ == '__main__':
    for draw in (hero, brickweb, quickstart, brickdocs, season, outreach):
        draw()
