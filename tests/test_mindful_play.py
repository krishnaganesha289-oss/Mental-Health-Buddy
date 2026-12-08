from __future__ import annotations

from pathlib import Path

import pytest

from modules.mindful_play import (
    BOTTLE_CAPACITY,
    COLORING_TEMPLATES,
    DIFFICULTY,
    NUMBER_COLORS,
    PAINTING_TEMPLATES,
    activity_recommendations,
    clear_saved_artworks,
    completed_bottles,
    fill_coloring_region,
    fill_numbered_region,
    generate_bottle_puzzle,
    generate_bottle_puzzle_with_solution,
    legal_transfer,
    list_saved_artworks,
    memory_cards,
    puzzle_complete,
    region_numbers,
    render_bottle_svg,
    render_coloring_svg,
    render_paint_by_numbers_svg,
    save_artwork,
    transfer_layer,
    undo_artwork,
    undo_bottle_move,
)


def test_coloring_regions_are_interactive_and_palette_colors_are_applied() -> None:
    for template, artwork in COLORING_TEMPLATES.items():
        region = artwork.regions[0]
        fills = fill_coloring_region(template, {}, region.key, "#AABBCC")
        rendered = render_coloring_svg(template, fills)
        assert fills[region.key] == "#AABBCC"
        assert f'id="{region.key}"' in rendered
        assert 'fill="#AABBCC"' in rendered


def test_coloring_rejects_unknown_regions_and_invalid_colors() -> None:
    with pytest.raises(ValueError, match="Unknown region"):
        fill_coloring_region("mandala", {}, "unknown", "#AABBCC")
    with pytest.raises(ValueError, match="hexadecimal"):
        fill_coloring_region("mandala", {}, "petal_1", "red")


def test_high_contrast_changes_svg_outlines_without_changing_game_rules() -> None:
    artwork = render_coloring_svg("mandala", high_contrast=True)
    bottle = render_bottle_svg(("color_1",), "Bottle 1", high_contrast=True)
    assert 'stroke="#111111"' in artwork
    assert 'stroke="#111111"' in bottle


def test_artwork_undo_restores_previous_regions() -> None:
    first = {"petal_1": "#AABBCC"}
    second = {**first, "petal_2": "#DDEEFF"}
    restored, remaining = undo_artwork([{}, first])
    assert restored == first
    assert remaining == [{}]
    with pytest.raises(ValueError, match="undo"):
        undo_artwork([])
    assert second != restored


def test_paint_by_numbers_only_fills_a_matching_number() -> None:
    for template in PAINTING_TEMPLATES:
        numbers = region_numbers(template)
        fills = {}
        for region, number in numbers.items():
            fills = fill_numbered_region(template, fills, region, number)
        assert set(fills) == set(numbers)
        assert all(color in NUMBER_COLORS for color in fills.values())
        svg = render_paint_by_numbers_svg(template, fills, selected_number=1)
        assert all(f'id="{region}"' in svg for region in numbers)

    with pytest.raises(ValueError, match="different number"):
        fill_numbered_region("Mandala", {}, "petal_1", 2)


def test_artwork_saves_with_consent_action_and_clear_is_scoped(tmp_path: Path) -> None:
    directory = tmp_path / "artwork"
    unrelated = directory / "keep.txt"
    directory.mkdir()
    unrelated.write_text("not artwork", encoding="utf-8")

    saved = save_artwork(directory, render_coloring_svg("mandala"))

    assert saved.exists()
    assert saved.read_text(encoding="utf-8").startswith("<svg")
    assert list_saved_artworks(directory) == [saved]
    assert clear_saved_artworks(directory) == 1
    assert not saved.exists()
    assert unrelated.read_text(encoding="utf-8") == "not artwork"


def test_bottle_rules_allow_only_capacity_and_color_matched_moves() -> None:
    state = (("red", "blue"), ("red",), (), ())
    assert not legal_transfer(state, 0, 1)
    assert legal_transfer(state, 0, 2)
    assert legal_transfer(state, 0, 0) is False
    assert legal_transfer(((), ("blue", "blue", "blue", "blue")), 1, 0) is True
    assert not legal_transfer((("red",), ("blue",) * BOTTLE_CAPACITY), 0, 1)
    assert not legal_transfer(((), ()), 0, 1)
    with pytest.raises(ValueError, match="matching destination"):
        transfer_layer(state, 0, 1)
    moved = transfer_layer(state, 0, 2)
    assert moved == (("red",), ("red",), ("blue",), ())


def test_bottle_completion_and_undo() -> None:
    state = (("red",) * 4, (), ("blue",) * 4)
    assert completed_bottles(state) == 2
    assert puzzle_complete(state)
    incomplete = (("red", "blue"), (), ("blue",) * 4)
    assert not puzzle_complete(incomplete)
    moved = transfer_layer((("red",), ()), 0, 1)
    restored, history = undo_bottle_move([(("red",), ())])
    assert restored == (("red",), ())
    assert history == []
    assert moved == ((), ("red",))
    with pytest.raises(ValueError, match="undo"):
        undo_bottle_move([])


@pytest.mark.parametrize("level,color_count", [("Easy", 3), ("Medium", 4), ("Difficult", 5)])
def test_generated_bottle_levels_have_legal_solutions(level: str, color_count: int) -> None:
    puzzle, solution = generate_bottle_puzzle_with_solution(level, seed=7)
    assert len({color for bottle in puzzle for color in bottle}) == color_count
    assert not puzzle_complete(puzzle)
    assert len(solution) >= 1

    state = puzzle
    for source, destination in solution:
        assert legal_transfer(state, source, destination)
        state = transfer_layer(state, source, destination)
    assert puzzle_complete(state)
    assert generate_bottle_puzzle(level, seed=7) == puzzle


def test_new_bottle_seed_changes_puzzle_for_replay() -> None:
    assert generate_bottle_puzzle("Easy", seed=0) != generate_bottle_puzzle(
        "Easy", seed=1
    )
    with pytest.raises(ValueError, match="difficulty"):
        generate_bottle_puzzle("Impossible", seed=0)


@pytest.mark.parametrize(
    "level,pairs",
    [("Easy", 2), ("Medium", 4), ("Difficult", 6)],
)
def test_memory_cards_are_pairs_and_seeded(level: str, pairs: int) -> None:
    cards = memory_cards(level, seed=3)
    assert len(cards) == pairs * 2
    assert all(cards.count(symbol) == 2 for symbol in set(cards))
    assert memory_cards(level, seed=3) == cards


def test_recommendations_use_only_the_explicit_preference() -> None:
    assert activity_recommendations("Something creative") == (
        "Colouring",
        "Paint by numbers",
    )
    with pytest.raises(ValueError, match="preference"):
        activity_recommendations("Guess my mood")
