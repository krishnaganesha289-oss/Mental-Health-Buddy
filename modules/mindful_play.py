"""Local game rules and SVG renderers for the optional Mindful Play Studio."""

from __future__ import annotations

import html
import random
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping, Sequence


@dataclass(frozen=True)
class Region:
    key: str
    label: str
    shape: str
    attributes: Mapping[str, str]
    center: tuple[int, int]


@dataclass(frozen=True)
class ColoringTemplate:
    title: str
    description: str
    regions: tuple[Region, ...]


MANDALA = ColoringTemplate(
    "Mandala",
    "A balanced circle of petals and a quiet center.",
    tuple(
        [
            Region(
                f"petal_{index + 1}",
                f"Petal {index + 1}",
                "ellipse",
                {
                    "cx": "160",
                    "cy": "99",
                    "rx": "25",
                    "ry": "61",
                    "transform": f"rotate({index * 45} 160 160)",
                },
                (160, 99),
            )
            for index in range(8)
        ]
        + [
            Region(
                "center",
                "Center",
                "circle",
                {"cx": "160", "cy": "160", "r": "31"},
                (160, 160),
            )
        ]
    ),
)

NATURE = ColoringTemplate(
    "Nature",
    "A sun, rolling hills, a stream, and leafy branches.",
    (
        Region("sun", "Sun", "circle", {"cx": "239", "cy": "78", "r": "30"}, (239, 78)),
        Region(
            "distant_hill",
            "Distant hill",
            "path",
            {"d": "M20 205 Q80 100 155 204 Z"},
            (87, 181),
        ),
        Region(
            "near_hill",
            "Near hill",
            "path",
            {"d": "M20 220 Q115 130 210 220 Q260 165 300 210 L300 290 L20 290 Z"},
            (150, 247),
        ),
        Region(
            "stream",
            "Stream",
            "path",
            {"d": "M135 205 Q178 220 157 290 L218 290 Q209 226 184 203 Z"},
            (178, 252),
        ),
        Region(
            "leaf_left",
            "Left leaf",
            "ellipse",
            {"cx": "75", "cy": "111", "rx": "24", "ry": "43", "transform": "rotate(-40 75 111)"},
            (75, 111),
        ),
        Region(
            "leaf_right",
            "Right leaf",
            "ellipse",
            {"cx": "112", "cy": "93", "rx": "22", "ry": "39", "transform": "rotate(38 112 93)"},
            (112, 93),
        ),
    ),
)

GEOMETRIC = ColoringTemplate(
    "Geometric",
    "A simple arrangement of broad, fillable shapes.",
    (
        Region("top_left", "Top left", "polygon", {"points": "35,35 160,35 95,150"}, (94, 73)),
        Region("top_right", "Top right", "polygon", {"points": "160,35 285,35 225,150"}, (227, 73)),
        Region("middle_left", "Middle left", "polygon", {"points": "35,35 95,150 35,270"}, (58, 153)),
        Region("middle", "Middle", "polygon", {"points": "95,150 160,35 225,150 160,270"}, (160, 145)),
        Region("middle_right", "Middle right", "polygon", {"points": "225,150 285,35 285,270"}, (261, 153)),
        Region("bottom_left", "Bottom left", "polygon", {"points": "35,270 95,150 160,270"}, (95, 231)),
        Region("bottom_right", "Bottom right", "polygon", {"points": "160,270 225,150 285,270"}, (225, 231)),
    ),
)

COLORING_TEMPLATES: dict[str, ColoringTemplate] = {
    "mandala": MANDALA,
    "nature": NATURE,
    "geometric": GEOMETRIC,
}

PAINTING_TEMPLATES = {
    "Mandala": MANDALA,
    "Nature": NATURE,
    "Geometric": GEOMETRIC,
}

COLOR_PALETTES: dict[str, tuple[str, ...]] = {
    "Quiet lake": ("#8DB7B1", "#BED3C5", "#D9C8AE", "#D18B70", "#758A9A"),
    "Garden": ("#668C69", "#A9BD80", "#E1B75B", "#D88B78", "#8F7193"),
    "Soft sunset": ("#C77D5A", "#DBA783", "#E7D2A6", "#9E8DAA", "#71899A"),
}

NUMBER_COLORS = ("#8DB7B1", "#D9A46F", "#8D8EBB", "#9DAD75")
COLOR_NAMES = ("Teal", "Apricot", "Lavender", "Leaf")
LIQUID_COLORS = {
    "color_1": "#8DB7B1",
    "color_2": "#D9A46F",
    "color_3": "#8D8EBB",
    "color_4": "#9DAD75",
    "color_5": "#C77D5A",
}
SVG_STROKE = "#34434B"
_HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _safe_color(value: str) -> str:
    if not _HEX_COLOR.fullmatch(value):
        raise ValueError("Colors must be six-digit hexadecimal values")
    return value


def _svg_start(title: str) -> list[str]:
    return [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 320" '
        'role="img" aria-labelledby="art-title">',
        f"<title id=\"art-title\">{html.escape(title)}</title>",
        '<rect width="320" height="320" rx="18" fill="#FBFAF7"/>',
    ]


def render_coloring_svg(
    template: str,
    fills: Mapping[str, str] | None = None,
    *,
    high_contrast: bool = False,
) -> str:
    """Render a template with the chosen local region colors."""
    try:
        artwork = COLORING_TEMPLATES[template]
    except KeyError as exc:
        raise ValueError(f"Unknown coloring template: {template}") from exc
    colors = fills or {}
    parts = _svg_start(f"{artwork.title} coloring")
    stroke = "#111111" if high_contrast else SVG_STROKE
    stroke_width = "4" if high_contrast else "2.5"
    for region in artwork.regions:
        attributes = " ".join(
            f'{key}="{html.escape(value, quote=True)}"'
            for key, value in region.attributes.items()
        )
        fill = _safe_color(colors.get(region.key, "#FFFFFF"))
        parts.append(
            f'<{region.shape} id="{region.key}" {attributes} fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{stroke_width}" stroke-linejoin="round"/>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def fill_coloring_region(
    template: str,
    fills: Mapping[str, str],
    region_key: str,
    color: str,
) -> dict[str, str]:
    """Return artwork state with one known region filled."""
    if template not in COLORING_TEMPLATES:
        raise ValueError(f"Unknown coloring template: {template}")
    if region_key not in {region.key for region in COLORING_TEMPLATES[template].regions}:
        raise ValueError(f"Unknown region: {region_key}")
    updated = dict(fills)
    updated[region_key] = _safe_color(color)
    return updated


def undo_artwork(
    history: Sequence[Mapping[str, str]],
) -> tuple[dict[str, str], list[dict[str, str]]]:
    """Restore the last artwork snapshot or report that undo is unavailable."""
    if not history:
        raise ValueError("There is no artwork change to undo")
    return dict(history[-1]), [dict(snapshot) for snapshot in history[:-1]]


def render_paint_by_numbers_svg(
    template: str,
    fills: Mapping[str, str] | None = None,
    selected_number: int | None = None,
    *,
    high_contrast: bool = False,
) -> str:
    """Render numbered fillable regions and emphasize the selected number."""
    try:
        artwork = PAINTING_TEMPLATES[template]
    except KeyError as exc:
        raise ValueError(f"Unknown paint-by-numbers template: {template}") from exc
    colors = fills or {}
    parts = _svg_start(f"{artwork.title} paint by numbers")
    stroke = "#111111" if high_contrast else SVG_STROKE
    for index, region in enumerate(artwork.regions):
        number = index % len(NUMBER_COLORS) + 1
        fill = _safe_color(colors.get(region.key, "#FFFFFF"))
        highlight = selected_number == number and region.key not in colors
        stroke_width = "4" if highlight or high_contrast else "2.5"
        attributes = " ".join(
            f'{key}="{html.escape(value, quote=True)}"'
            for key, value in region.attributes.items()
        )
        parts.append(
            f'<{region.shape} id="{region.key}" {attributes} fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{stroke_width}" '
            'stroke-linejoin="round"/>'
        )
        x, y = region.center
        parts.append(
            f'<text x="{x}" y="{y}" text-anchor="middle" dominant-baseline="middle" '
            'font-family="sans-serif" font-size="15" font-weight="700" '
            f'fill="{stroke}">{number}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def region_numbers(template: str) -> dict[str, int]:
    """Map every paint-by-numbers region to its fill number."""
    if template not in PAINTING_TEMPLATES:
        raise ValueError(f"Unknown paint-by-numbers template: {template}")
    return {
        region.key: index % len(NUMBER_COLORS) + 1
        for index, region in enumerate(PAINTING_TEMPLATES[template].regions)
    }


def fill_numbered_region(
    template: str,
    fills: Mapping[str, str],
    region_key: str,
    selected_number: int,
) -> dict[str, str]:
    """Fill a numbered region only when the selected number matches it."""
    numbers = region_numbers(template)
    if region_key not in numbers:
        raise ValueError(f"Unknown region: {region_key}")
    if (
        isinstance(selected_number, bool)
        or not isinstance(selected_number, int)
        or selected_number < 1
        or selected_number > len(NUMBER_COLORS)
    ):
        raise ValueError("Select a number from the available palette")
    if numbers[region_key] != selected_number:
        raise ValueError("That region belongs to a different number")
    updated = dict(fills)
    updated[region_key] = NUMBER_COLORS[selected_number - 1]
    return updated


def save_artwork(directory: Path, svg: str) -> Path:
    """Save an explicitly approved SVG locally with a non-identifying filename."""
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"artwork-{stamp}.svg"
    path.write_text(svg, encoding="utf-8")
    return path


def list_saved_artworks(directory: Path) -> list[Path]:
    """List only SVG files created by the artwork save action."""
    return sorted(directory.glob("artwork-*.svg"), reverse=True) if directory.exists() else []


def clear_saved_artworks(directory: Path) -> int:
    """Delete saved artwork files and leave unrelated files untouched."""
    files = list_saved_artworks(directory)
    for path in files:
        path.unlink()
    return len(files)


Bottle = tuple[str, ...]
BottleState = tuple[Bottle, ...]
BOTTLE_CAPACITY = 4
DIFFICULTY = {
    "Easy": (3, 8),
    "Medium": (4, 14),
    "Difficult": (5, 22),
}


def legal_transfer(
    state: Sequence[Sequence[str]],
    source: int,
    destination: int,
    capacity: int = BOTTLE_CAPACITY,
) -> bool:
    """Whether one top layer may move to an empty or matching bottle."""
    if source < 0 or destination < 0 or source >= len(state) or destination >= len(state):
        return False
    if source == destination or not state[source] or len(state[destination]) >= capacity:
        return False
    return not state[destination] or state[destination][-1] == state[source][-1]


def transfer_layer(
    state: Sequence[Sequence[str]],
    source: int,
    destination: int,
    capacity: int = BOTTLE_CAPACITY,
) -> BottleState:
    """Move exactly one top layer, raising ValueError for illegal moves."""
    if not legal_transfer(state, source, destination, capacity):
        raise ValueError("Choose a non-empty bottle and an empty or matching destination")
    updated = [list(bottle) for bottle in state]
    color = updated[source].pop()
    updated[destination].append(color)
    return tuple(tuple(bottle) for bottle in updated)


def undo_bottle_move(
    history: Sequence[BottleState],
) -> tuple[BottleState, list[BottleState]]:
    """Return the last bottle state and the remaining undo history."""
    if not history:
        raise ValueError("There is no bottle move to undo")
    return history[-1], list(history[:-1])


def completed_bottles(
    state: Sequence[Sequence[str]], capacity: int = BOTTLE_CAPACITY
) -> int:
    """Count bottles filled to capacity with a single color."""
    return sum(
        len(bottle) == capacity and len(set(bottle)) == 1
        for bottle in state
    )


def puzzle_complete(
    state: Sequence[Sequence[str]], capacity: int = BOTTLE_CAPACITY
) -> bool:
    """Return whether every non-empty bottle is complete."""
    return all(
        not bottle or (len(bottle) == capacity and len(set(bottle)) == 1)
        for bottle in state
    )


def render_bottle_svg(
    bottle: Sequence[str],
    label: str,
    capacity: int = BOTTLE_CAPACITY,
    selected: bool = False,
    high_contrast: bool = False,
) -> str:
    """Render a transparent bottle with its liquid layers drawn bottom-up."""
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 90 170" role="img" '
        f'aria-label="{html.escape(label)}">',
        f'<title>{html.escape(label)}</title>',
        '<path d="M32 12 H58 V30 L70 43 V150 Q70 158 62 158 H28 Q20 158 20 150 V43 L32 30 Z" '
        f'fill="rgba(255,255,255,0.28)" stroke="{"#111111" if high_contrast else "#2F6F6B" if selected else SVG_STROKE}" '
        f'stroke-width="{4 if high_contrast or selected else 2.5}" stroke-linejoin="round"/>',
    ]
    layer_height = 25
    for index, color in enumerate(bottle):
        y = 151 - (index + 1) * layer_height
        fill = LIQUID_COLORS.get(color, "#A7B2B7")
        parts.append(
            f'<rect x="22" y="{y}" width="46" height="{layer_height}" '
            f'fill="{fill}" stroke="#FFFFFF" stroke-width="1"/>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _predecessors(
    state: BottleState, capacity: int
) -> list[tuple[BottleState, int, int]]:
    """Find states with one legal move into ``state`` for guaranteed solvable scrambles."""
    candidates: list[tuple[BottleState, int, int]] = []
    for source in range(len(state)):
        if len(state[source]) >= capacity:
            continue
        for destination, bottle in enumerate(state):
            if source == destination or not bottle:
                continue
            color = bottle[-1]
            remaining_destination = bottle[:-1]
            if remaining_destination and remaining_destination[-1] != color:
                continue
            previous = [list(item) for item in state]
            previous[destination].pop()
            previous[source].append(color)
            candidate = tuple(tuple(item) for item in previous)
            if (
                legal_transfer(candidate, source, destination, capacity)
                and transfer_layer(candidate, source, destination, capacity) == state
            ):
                candidates.append((candidate, source, destination))
    return candidates


def _scramble_score(state: BottleState) -> tuple[int, int, int]:
    mixed = [bottle for bottle in state if len(set(bottle)) > 1]
    boundaries = sum(
        sum(left != right for left, right in zip(bottle, bottle[1:]))
        for bottle in state
    )
    return len(mixed), boundaries, sum(map(len, mixed))


def generate_bottle_puzzle(
    level: str, seed: int | None = None, capacity: int = BOTTLE_CAPACITY
) -> BottleState:
    """Create a shuffled-but-solvable state by reversing legal one-layer moves."""
    state, _ = generate_bottle_puzzle_with_solution(level, seed, capacity)
    return state


def generate_bottle_puzzle_with_solution(
    level: str, seed: int | None = None, capacity: int = BOTTLE_CAPACITY
) -> tuple[BottleState, tuple[tuple[int, int], ...]]:
    """Create a puzzle and its legal route to completion for verification."""
    if level not in DIFFICULTY:
        raise ValueError(f"Unknown difficulty: {level}")
    color_count, reverse_steps = DIFFICULTY[level]
    colors = tuple(f"color_{index + 1}" for index in range(color_count))
    goal: BottleState = tuple(
        tuple(color for _ in range(capacity)) for color in colors
    ) + ((), ())
    state = goal
    visited = {state}
    solution: list[tuple[int, int]] = []
    rng = random.Random(seed)
    for _ in range(reverse_steps):
        candidates = [
            item for item in _predecessors(state, capacity) if item[0] not in visited
        ]
        if not candidates:
            break
        best_score = max(_scramble_score(candidate[0]) for candidate in candidates)
        best = [
            candidate
            for candidate in candidates
            if _scramble_score(candidate[0]) == best_score
        ]
        state, source, destination = rng.choice(best)
        solution.insert(0, (source, destination))
        visited.add(state)
    if state == goal:
        raise RuntimeError("Could not generate a non-trivial bottle puzzle")
    return state, tuple(solution)


MEMORY_SYMBOLS = ("●", "▲", "■", "◆", "★", "♥")


def memory_cards(difficulty: str, seed: int | None = None) -> tuple[str, ...]:
    """Return a shuffled, deterministic set of matching memory cards."""
    pairs_by_level = {"Easy": 2, "Medium": 4, "Difficult": 6}
    if difficulty not in pairs_by_level:
        raise ValueError(f"Unknown difficulty: {difficulty}")
    pairs = pairs_by_level[difficulty]
    symbols = MEMORY_SYMBOLS[:pairs]
    cards = list(symbols + symbols)
    random.Random(seed).shuffle(cards)
    return tuple(cards)


PATTERN_PUZZLES = {
    "Easy": (
        {"sequence": ("○", "△", "○", "△"), "options": ("○", "△", "□"), "answer": "○"},
        {"sequence": ("●", "●", "▲", "●", "●"), "options": ("●", "▲", "■"), "answer": "▲"},
    ),
    "Medium": (
        {"sequence": ("1", "2", "4", "8"), "options": ("10", "12", "16"), "answer": "16"},
        {"sequence": ("A", "C", "E", "G"), "options": ("H", "I", "J"), "answer": "I"},
    ),
    "Difficult": (
        {"sequence": ("2", "3", "5", "8", "12"), "options": ("15", "17", "18"), "answer": "17"},
        {"sequence": ("1", "4", "9", "16"), "options": ("20", "25", "30"), "answer": "25"},
    ),
}

LOGIC_PUZZLES = {
    "Easy": (
        {"question": "A book is on the table. You move the table. What moves with it?", "options": ("The book", "The room", "The floor"), "answer": "The book"},
        {"question": "Which is heavier: a kilogram of cotton or a kilogram of rice?", "options": ("Cotton", "Rice", "They weigh the same"), "answer": "They weigh the same"},
    ),
    "Medium": (
        {"question": "A clock shows 3:00. What is the angle between its hands?", "options": ("45 degrees", "90 degrees", "180 degrees"), "answer": "90 degrees"},
        {"question": "If every tulip is a flower, which statement must be true?", "options": ("Every flower is a tulip", "Some tulips are flowers", "Every tulip is a flower"), "answer": "Every tulip is a flower"},
    ),
    "Difficult": (
        {"question": "Three boxes are labeled apples, oranges, and mixed. Every label is wrong. Which box should you sample first?", "options": ("The box labeled apples", "The box labeled oranges", "The box labeled mixed"), "answer": "The box labeled mixed"},
        {"question": "A number is doubled, then 6 is added, giving 20. What was the number?", "options": ("6", "7", "8"), "answer": "7"},
    ),
}

SHAPE_MATCH_PUZZLES = {
    "Easy": (("●", ("●", "▲", "■")), ("◆", ("■", "◆", "★"))),
    "Medium": (("⬟", ("⬟", "⬢", "◈")), ("◉", ("◎", "◉", "⊙"))),
    "Difficult": (("⏣", ("⬡", "⏢", "⏣")), ("✥", ("✣", "✥", "✤"))),
}


def activity_recommendations(preference: str) -> tuple[str, ...]:
    """Map an explicit user preference to optional activities without mood inference."""
    recommendations = {
        "Something relaxing": ("Colouring", "Bottle sorting"),
        "Something creative": ("Colouring", "Paint by numbers"),
        "Help me focus": ("Pattern recognition", "Visual memory"),
        "A short puzzle": ("Shape matching", "Beginner logic"),
    }
    if preference not in recommendations:
        raise ValueError(f"Unknown activity preference: {preference}")
    return recommendations[preference]
