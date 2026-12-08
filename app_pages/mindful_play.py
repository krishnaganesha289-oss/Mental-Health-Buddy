"""Short, optional creative and cognitive activities kept in local session state."""

from __future__ import annotations

import time
from pathlib import Path

import streamlit as st

from modules.mindful_play import (
    BOTTLE_CAPACITY,
    COLORING_TEMPLATES,
    COLOR_PALETTES,
    COLOR_NAMES,
    DIFFICULTY,
    LOGIC_PUZZLES,
    NUMBER_COLORS,
    PAINTING_TEMPLATES,
    PATTERN_PUZZLES,
    SHAPE_MATCH_PUZZLES,
    activity_recommendations,
    clear_saved_artworks,
    completed_bottles,
    fill_coloring_region,
    fill_numbered_region,
    generate_bottle_puzzle,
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
from utils.app_state import get_settings

st.title("Mindful Play Studio", icon=":material/palette:")
st.caption(
    "A quiet space for optional, short activities. There are no scores, streaks, "
    "leaderboards, sound effects, or saved activity histories."
)

preference = st.segmented_control(
    "What would you like right now?",
    ["Something relaxing", "Help me focus", "Something creative", "A short puzzle"],
    default="Something relaxing",
    key="play_preference",
)
recommendations = activity_recommendations(preference)
st.caption(
    "A couple of optional ideas: "
    + " or ".join(recommendations)
    + ". Choose anything that feels right; nothing is inferred about your mood."
)

activities = [
    "Colouring",
    "Paint by numbers",
    "Bottle sorting",
    "Pattern recognition",
    "Shape matching",
    "Visual memory",
    "Beginner logic",
]
activity = st.selectbox(
    "Choose an activity",
    options=activities,
    index=activities.index(recommendations[0]),
    key="play_activity",
)
high_contrast = st.toggle(
    "High-contrast visuals",
    value=False,
    key="play_high_contrast",
)
st.divider()

artwork_directory = Path(get_settings().db_path).expanduser().parent / "mindful_artwork"

if activity == "Colouring":
    st.subheader("Relaxing colouring")
    st.caption("Choose a palette or any custom colour, then tap a region to fill it.")
    template = st.selectbox(
        "Colouring template",
        options=list(COLORING_TEMPLATES),
        format_func=lambda value: COLORING_TEMPLATES[value].title,
        key="colouring_template",
    )
    if st.session_state.get("colouring_active_template") != template:
        st.session_state["colouring_active_template"] = template
        st.session_state["colouring_fills"] = {}
        st.session_state["colouring_undo"] = []

    palette = st.selectbox(
        "Colour palette",
        options=list(COLOR_PALETTES),
        key="colouring_palette",
    )
    palette_color = st.selectbox(
        "Palette colour",
        options=COLOR_PALETTES[palette],
        format_func=lambda value: f"{value}",
        key=f"colouring_palette_color_{palette}",
    )
    color = st.color_picker(
        "Choose any colour",
        value=palette_color,
        key=f"colouring_custom_{palette}_{palette_color}",
    )
    fills = st.session_state["colouring_fills"]
    artwork = render_coloring_svg(template, fills, high_contrast=high_contrast)
    st.html(artwork, width="stretch")
    controls = st.container(horizontal=True, vertical_alignment="center")
    if controls.button(
        "Undo last colour",
        key="colouring_undo_button",
        disabled=not st.session_state["colouring_undo"],
        icon=":material/undo:",
    ):
        fills, history = undo_artwork(st.session_state["colouring_undo"])
        st.session_state["colouring_fills"] = fills
        st.session_state["colouring_undo"] = history
        st.rerun()
    if controls.button(
        "Reset template",
        key="colouring_reset_button",
        icon=":material/restart_alt:",
    ):
        st.session_state["colouring_fills"] = {}
        st.session_state["colouring_undo"] = []
        st.rerun()

    st.markdown("#### Tap a region to colour it")
    region_columns = st.columns(3)
    for index, region in enumerate(COLORING_TEMPLATES[template].regions):
        if region_columns[index % len(region_columns)].button(
            region.label,
            key=f"colour-region-{template}-{region.key}",
            width="stretch",
        ):
            st.session_state["colouring_undo"].append(dict(fills))
            st.session_state["colouring_fills"] = fill_coloring_region(
                template, fills, region.key, color
            )
            st.rerun()

    st.download_button(
        "Download this artwork",
        data=artwork.encode("utf-8"),
        file_name=f"colouring-{template}.svg",
        mime="image/svg+xml",
        icon=":material/download:",
        width="stretch",
    )
    save_consent = st.checkbox(
        "I agree to save this SVG locally in the app's data folder.",
        key="colouring_save_consent",
    )
    if st.button(
        "Save artwork locally",
        disabled=not save_consent,
        key="colouring_save_button",
        icon=":material/save:",
    ):
        saved_path = save_artwork(artwork_directory, artwork)
        st.success(f"Artwork saved locally as {saved_path.name}.")

elif activity == "Paint by numbers":
    st.subheader("Paint by numbers")
    st.caption("Choose a number, then fill the highlighted regions with that number.")
    template = st.selectbox(
        "Numbered illustration",
        options=list(PAINTING_TEMPLATES),
        key="paint_template",
    )
    if st.session_state.get("paint_active_template") != template:
        st.session_state["paint_active_template"] = template
        st.session_state["paint_fills"] = {}
        st.session_state["paint_undo"] = []
        st.session_state["paint_completion_announced"] = False

    selected_number = st.selectbox(
        "Selected number",
        options=range(1, len(NUMBER_COLORS) + 1),
        format_func=lambda number: (
            f"{number} · {COLOR_NAMES[number - 1]}"
        ),
        key="paint_selected_number",
    )
    st.html(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="260" height="42" '
        f'role="img" aria-label="Selected colour {COLOR_NAMES[selected_number - 1]}">'
        f'<circle cx="18" cy="21" r="13" fill="{NUMBER_COLORS[selected_number - 1]}"/>'
        f'<text x="42" y="26" font-family="sans-serif" font-size="16">'
        f'Number {selected_number}: {COLOR_NAMES[selected_number - 1]}</text></svg>',
        width="stretch",
    )

    fills = st.session_state["paint_fills"]
    numbers = region_numbers(template)
    total_regions = len(numbers)
    filled_regions = len(fills)
    st.progress(
        filled_regions / total_regions,
        text=f"{filled_regions} of {total_regions} regions complete",
    )
    artwork = render_paint_by_numbers_svg(
        template, fills, selected_number, high_contrast=high_contrast
    )
    st.html(artwork, width="stretch")

    controls = st.container(horizontal=True, vertical_alignment="center")
    if controls.button(
        "Undo last region",
        key="paint_undo_button",
        disabled=not st.session_state["paint_undo"],
        icon=":material/undo:",
    ):
        fills, history = undo_artwork(st.session_state["paint_undo"])
        st.session_state["paint_fills"] = fills
        st.session_state["paint_undo"] = history
        st.session_state["paint_completion_announced"] = False
        st.rerun()
    if controls.button(
        "Restart artwork",
        key="paint_reset_button",
        icon=":material/restart_alt:",
    ):
        st.session_state["paint_fills"] = {}
        st.session_state["paint_undo"] = []
        st.session_state["paint_completion_announced"] = False
        st.rerun()

    st.markdown("#### Fill a matching numbered region")
    region_columns = st.columns(3)
    for index, region in enumerate(PAINTING_TEMPLATES[template].regions):
        matching = numbers[region.key] == selected_number
        if region_columns[index % len(region_columns)].button(
            f"#{numbers[region.key]} · {region.label}",
            key=f"paint-region-{template}-{region.key}",
            disabled=not matching or region.key in fills,
            width="stretch",
        ):
            st.session_state["paint_undo"].append(dict(fills))
            st.session_state["paint_fills"] = fill_numbered_region(
                template, fills, region.key, selected_number
            )
            st.rerun()

    if filled_regions == total_regions:
        st.success("All regions are complete. Take a moment to enjoy your artwork.")
        if not st.session_state["paint_completion_announced"]:
            st.toast("Artwork complete.", icon=":material/check_circle:")
            st.session_state["paint_completion_announced"] = True
    st.download_button(
        "Download this artwork",
        data=artwork.encode("utf-8"),
        file_name=f"paint-by-numbers-{template.lower().replace(' ', '-')}.svg",
        mime="image/svg+xml",
        icon=":material/download:",
        width="stretch",
    )
    save_consent = st.checkbox(
        "I agree to save this SVG locally in the app's data folder.",
        key="paint_save_consent",
    )
    if st.button(
        "Save artwork locally",
        disabled=not save_consent,
        key="paint_save_button",
        icon=":material/save:",
    ):
        saved_path = save_artwork(artwork_directory, artwork)
        st.success(f"Artwork saved locally as {saved_path.name}.")

elif activity == "Bottle sorting":
    st.subheader("Bottle colour sorting")
    st.caption(
        "Move one top layer at a time. A layer can go only into an empty bottle "
        "or onto the same colour."
    )
    level = st.selectbox(
        "Difficulty",
        options=list(DIFFICULTY),
        key="bottle_difficulty",
    )
    if st.session_state.get("bottle_active_level") != level:
        st.session_state["bottle_active_level"] = level
        st.session_state["bottle_seed"] = 0
        initial = generate_bottle_puzzle(level, seed=0)
        st.session_state["bottle_initial"] = initial
        st.session_state["bottle_state"] = initial
        st.session_state["bottle_undo"] = []
        st.session_state["bottle_moves"] = 0
        st.session_state["bottle_completion_announced"] = False
        st.session_state["bottle_select_version"] = (
            st.session_state.get("bottle_select_version", 0) + 1
        )
        st.session_state["bottle_timer_start"] = time.monotonic()

    timer_enabled = st.checkbox(
        "Show an optional elapsed-time counter",
        value=False,
        key="bottle_timer_enabled",
    )
    state = st.session_state["bottle_state"]
    moves = int(st.session_state["bottle_moves"])
    timer_start = float(st.session_state["bottle_timer_start"])
    with st.container(horizontal=True):
        st.metric("Moves", moves)
        if timer_enabled:
            st.metric("Elapsed", f"{int(time.monotonic() - timer_start)} sec")
        st.metric("Completed bottles", f"{completed_bottles(state)}/{len(state) - 2}")

    source_choice = st.selectbox(
        "Select a bottle to pour from",
        options=[None, *range(len(state))],
        format_func=lambda index: (
            "Choose a source bottle" if index is None else f"Bottle {index + 1}"
        ),
        key=f"bottle-source-{st.session_state['bottle_select_version']}",
    )
    for start in range(0, len(state), 4):
        bottle_columns = st.columns(min(4, len(state) - start))
        for offset, bottle_index in enumerate(range(start, min(start + 4, len(state)))):
            with bottle_columns[offset]:
                st.html(
                    render_bottle_svg(
                        state[bottle_index],
                        f"Bottle {bottle_index + 1}",
                        selected=source_choice == bottle_index,
                        high_contrast=high_contrast,
                    ),
                    width=110,
                )
                if state[bottle_index] and len(set(state[bottle_index])) == 1 and len(state[bottle_index]) == BOTTLE_CAPACITY:
                    st.caption("Complete")
                elif not state[bottle_index]:
                    st.caption("Empty")
                else:
                    st.caption(f"{len(state[bottle_index])} layers")

    if source_choice is not None:
        st.markdown("#### Choose a legal destination")
        destination_columns = st.columns(min(4, len(state)))
        for index, destination in enumerate(range(len(state))):
            column = destination_columns[index % len(destination_columns)]
            if index and index % 4 == 0:
                destination_columns = st.columns(min(4, len(state) - index))
                column = destination_columns[0]
            if column.button(
                f"Bottle {destination + 1}",
                key=f"bottle-destination-{st.session_state['bottle_select_version']}-{destination}",
                disabled=not legal_transfer(state, source_choice, destination),
                width="stretch",
            ):
                st.session_state["bottle_undo"].append(state)
                st.session_state["bottle_state"] = transfer_layer(
                    state, source_choice, destination
                )
                st.session_state["bottle_moves"] += 1
                st.session_state["bottle_select_version"] += 1
                st.rerun()

    bottle_controls = st.container(horizontal=True, vertical_alignment="center")
    if bottle_controls.button(
        "Undo move",
        key="bottle_undo_button",
        disabled=not st.session_state["bottle_undo"],
        icon=":material/undo:",
    ):
        state, history = undo_bottle_move(st.session_state["bottle_undo"])
        st.session_state["bottle_state"] = state
        st.session_state["bottle_undo"] = history
        st.session_state["bottle_moves"] = max(0, moves - 1)
        st.session_state["bottle_completion_announced"] = False
        st.session_state["bottle_select_version"] += 1
        st.rerun()
    if bottle_controls.button(
        "Restart puzzle",
        key="bottle_restart_button",
        icon=":material/restart_alt:",
    ):
        st.session_state["bottle_state"] = st.session_state["bottle_initial"]
        st.session_state["bottle_undo"] = []
        st.session_state["bottle_moves"] = 0
        st.session_state["bottle_completion_announced"] = False
        st.session_state["bottle_select_version"] += 1
        st.session_state["bottle_timer_start"] = time.monotonic()
        st.rerun()
    if bottle_controls.button(
        "New puzzle",
        key="bottle_new_button",
        icon=":material/refresh:",
    ):
        seed = int(st.session_state["bottle_seed"]) + 1
        initial = generate_bottle_puzzle(level, seed=seed)
        st.session_state["bottle_seed"] = seed
        st.session_state["bottle_initial"] = initial
        st.session_state["bottle_state"] = initial
        st.session_state["bottle_undo"] = []
        st.session_state["bottle_moves"] = 0
        st.session_state["bottle_completion_announced"] = False
        st.session_state["bottle_select_version"] += 1
        st.session_state["bottle_timer_start"] = time.monotonic()
        st.rerun()
    if puzzle_complete(state):
        st.success("Puzzle complete. You sorted every bottle.")
        if not st.session_state["bottle_completion_announced"]:
            st.toast("Puzzle complete.", icon=":material/check_circle:")
            st.session_state["bottle_completion_announced"] = True

else:
    st.subheader("Light cognitive puzzles")
    st.caption("A few gentle rounds, with no timer and no score to chase.")
    level = st.selectbox(
        "Difficulty",
        options=list(DIFFICULTY),
        key="cognitive_difficulty",
    )
    puzzle_activity = activity
    round_number = int(st.session_state.get("cognitive_round", 0))
    if st.button(
        "Restart or replay",
        key="cognitive_restart",
        icon=":material/restart_alt:",
    ):
        round_number += 1
        st.session_state["cognitive_round"] = round_number
        st.session_state["cognitive_active_key"] = None
        st.rerun()

    cognitive_key = (puzzle_activity, level, round_number)
    if st.session_state.get("cognitive_active_key") != cognitive_key:
        st.session_state["cognitive_active_key"] = cognitive_key
        st.session_state["cognitive_completed"] = False
        st.session_state["cognitive_feedback"] = ""
        st.session_state["memory_matched"] = set()
        st.session_state["memory_flipped"] = []
        st.session_state["memory_attempts"] = 0
        st.session_state["memory_cards"] = memory_cards(
            level, seed=round_number
        )

    if puzzle_activity == "Pattern recognition":
        puzzles = PATTERN_PUZZLES[level]
        puzzle = puzzles[round_number % len(puzzles)]
        st.markdown("#### What comes next?")
        st.markdown("  →  ".join(puzzle["sequence"]))
        for answer in puzzle["options"]:
            if st.button(
                answer,
                key=f"pattern-answer-{round_number}-{answer}",
                disabled=st.session_state["cognitive_completed"],
                width="stretch",
            ):
                if answer == puzzle["answer"]:
                    st.session_state["cognitive_completed"] = True
                    st.session_state["cognitive_feedback"] = "That fits the pattern."
                else:
                    st.session_state["cognitive_feedback"] = "Not quite. Take another look."
                st.rerun()

    elif puzzle_activity == "Shape matching":
        target, choices = SHAPE_MATCH_PUZZLES[level][round_number % 2]
        st.markdown("#### Find the matching shape")
        st.markdown(f"## {target}")
        for answer in choices:
            if st.button(
                answer,
                key=f"shape-answer-{round_number}-{answer}",
                disabled=st.session_state["cognitive_completed"],
                width="stretch",
            ):
                if answer == target:
                    st.session_state["cognitive_completed"] = True
                    st.session_state["cognitive_feedback"] = "You found the match."
                else:
                    st.session_state["cognitive_feedback"] = "That is a different shape. Try again."
                st.rerun()

    elif puzzle_activity == "Visual memory":
        cards = st.session_state["memory_cards"]
        matched = st.session_state["memory_matched"]
        flipped = st.session_state["memory_flipped"]
        st.markdown("#### Find the matching pairs")
        st.caption("Turn over two cards at a time. When they do not match, hide them to continue.")
        for start in range(0, len(cards), 4):
            memory_columns = st.columns(min(4, len(cards) - start))
            for offset, card_index in enumerate(range(start, min(start + 4, len(cards)))):
                shown = card_index in matched or card_index in flipped
                if memory_columns[offset].button(
                    cards[card_index] if shown else "Show card",
                    key=f"memory-card-{round_number}-{card_index}",
                    disabled=card_index in matched or len(flipped) >= 2,
                    width="stretch",
                ):
                    flipped = [*flipped, card_index]
                    st.session_state["memory_flipped"] = flipped
                    if len(flipped) == 2:
                        st.session_state["memory_attempts"] += 1
                        if cards[flipped[0]] == cards[flipped[1]]:
                            st.session_state["memory_matched"] = (
                                set(matched) | set(flipped)
                            )
                            st.session_state["memory_flipped"] = []
                    st.rerun()
        if len(flipped) == 2 and cards[flipped[0]] != cards[flipped[1]]:
            if st.button(
                "Hide these cards",
                key=f"memory-hide-{round_number}",
                icon=":material/visibility_off:",
            ):
                st.session_state["memory_flipped"] = []
                st.rerun()
        st.caption(f"Pairs found: {len(matched) // 2} · Turns: {st.session_state['memory_attempts']}")
        if len(matched) == len(cards):
            st.session_state["cognitive_completed"] = True

    else:
        puzzles = LOGIC_PUZZLES[level]
        puzzle = puzzles[round_number % len(puzzles)]
        st.markdown("#### A small logic question")
        st.write(puzzle["question"])
        for answer in puzzle["options"]:
            if st.button(
                answer,
                key=f"logic-answer-{round_number}-{answer}",
                disabled=st.session_state["cognitive_completed"],
                width="stretch",
            ):
                if answer == puzzle["answer"]:
                    st.session_state["cognitive_completed"] = True
                    st.session_state["cognitive_feedback"] = "Correct. Nice reasoning."
                else:
                    st.session_state["cognitive_feedback"] = "Not quite. You can try another answer."
                st.rerun()

    if st.session_state["cognitive_feedback"]:
        if st.session_state["cognitive_completed"]:
            st.success(st.session_state["cognitive_feedback"])
        else:
            st.info(st.session_state["cognitive_feedback"])
    elif st.session_state["cognitive_completed"]:
        st.success("All pairs found. You can replay whenever you like.")

with st.expander("Saved artwork and privacy controls"):
    saved_artworks = list_saved_artworks(artwork_directory)
    if saved_artworks:
        st.caption(f"{len(saved_artworks)} artwork file(s) saved on this device.")
        for index, path in enumerate(saved_artworks):
            st.download_button(
                path.name,
                data=path.read_bytes(),
                file_name=path.name,
                mime="image/svg+xml",
                key=f"saved-artwork-{index}-{path.name}",
            )
    else:
        st.caption("No artwork has been saved.")
    st.caption(
        "Only artwork saved with your consent is stored in this app's local data folder. "
        "Game progress and private journal entries are not saved here."
    )
    clear_consent = st.checkbox(
        "I understand this will remove all saved Mindful Play artwork from this device.",
        key="clear_artwork_consent",
    )
    if st.button(
        "Clear saved artwork",
        disabled=not clear_consent,
        key="clear_artwork_button",
        icon=":material/delete:",
    ):
        removed = clear_saved_artworks(artwork_directory)
        st.success(f"Removed {removed} saved artwork file(s).")
        st.rerun()
