"""The planner's two pictures, as SVG: a thali for one dish's week and pots for the whole kitchen."""
import math
from html import escape

BOWLS = ("#c23f0a", "#2f7d32", "#0f6c7a", "#b3123f", "#a85f00", "#7a3e12", "#4f7016")
FONT = "font-family:'Baloo Da 2',sans-serif;font-weight:800;text-anchor:middle"


def thali(days, dish):
    """A steel plate with one bowl for each day. days holds (label, portions, is open); more portions, bigger bowl."""
    most = max((units for _, units, _ in days), default=0) or 1
    parts = []
    for n, (label, units, is_open) in enumerate(days):
        angle = 2 * math.pi * n / len(days) - math.pi / 2
        x, y = 330 + 200 * math.cos(angle), 330 + 200 * math.sin(angle)
        if not is_open:
            parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="48" fill="none" stroke="#6b747b" stroke-width="3" stroke-dasharray="7 7"/>'
                         f'<text x="{x:.0f}" y="{y:.0f}" font-size="21" fill="#3f474d">{escape(label)}</text>'
                         f'<text x="{x:.0f}" y="{y + 22:.0f}" font-size="17" fill="#3f474d">closed</text>')
            continue
        r = 40 + 40 * math.sqrt(units / most)
        parts.append(f'<circle cx="{x + 4:.0f}" cy="{y + 8:.0f}" r="{r:.0f}" fill="#b4bbc1"/><circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="#fafbfc"/>'
                     f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r - 7:.0f}" fill="{BOWLS[n % len(BOWLS)]}"/>'
                     f'<text x="{x:.0f}" y="{y + 8:.0f}" font-size="34" fill="#fff">{units}</text>'
                     f'<text x="{x:.0f}" y="{y + 28:.0f}" font-size="17" fill="#fff">{escape(label)}</text>')
    total = sum(units for _, units, _ in days)
    words = "; ".join(f"{label} {units if is_open else 'closed'}" for label, units, is_open in days)
    return (f'<svg viewBox="0 0 660 660" width="100%" style="{FONT}" role="img" aria-label="Portions of {escape(dish, True)}: {escape(words, True)}">'
            '<circle cx="330" cy="330" r="326" fill="#c9ced3"/><circle cx="330" cy="330" r="308" fill="#eef1f3"/>'
            f'{"".join(parts)}<circle cx="330" cy="330" r="92" fill="#fff8de"/>'
            f'<text x="330" y="344" font-size="66" fill="#5a1130">{total:,}</text><text x="330" y="376" font-size="22" fill="#5a1130">{escape(dish)}</text></svg>')


def pots(dishes):
    """One pot for each dish, filled against the busiest. dishes holds (name, portions)."""
    most = max((units for _, units in dishes), default=0) or 1
    parts = []
    for n, (name, units) in enumerate(dishes):
        deep = 215 * units / most
        parts.append(f'<g transform="translate({30 + 250 * n} 10)"><clipPath id="pot{n}"><path d="M0 20H190V170Q190 250 95 250Q0 250 0 170Z"/></clipPath>'
                     f'<path d="M0 20H190V170Q190 250 95 250Q0 250 0 170Z" fill="#7a1238"/>'
                     f'<rect y="{250 - deep:.0f}" width="190" height="{deep:.0f}" fill="{("#ff7a1a", "#ffd23f", "#8fd16a")[n % 3]}" clip-path="url(#pot{n})"/>'
                     f'<rect x="-14" y="8" width="218" height="20" rx="10" fill="#5a1130"/>'
                     f'<text x="95" y="205" font-size="50" fill="#3b0a20">{units:,}</text>'
                     f'<text x="95" y="290" font-size="25" fill="#5a1130">{escape(name)}</text></g>')
    words = "; ".join(f"{name} {units}" for name, units in dishes)
    width = 250 * max(len(dishes), 1)
    return (f'<svg viewBox="0 0 {width} 312" style="{FONT};width:100%;max-width:{width}px" role="img"'
            f' aria-label="Portions this week: {escape(words, True)}">{"".join(parts)}</svg>')
