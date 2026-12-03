"""Small, optional wellness activities.

Each activity explains its purpose and steps. Nothing here treats or cures a
condition, and users are never forced into an exercise.
"""

from __future__ import annotations

from dataclasses import dataclass

WELLNESS_DISCLAIMER = (
    "Wellness activities can support everyday coping. They are not a treatment "
    "for a mental health condition and do not replace professional care."
)

CATEGORIES: tuple[str, ...] = (
    "Breathing",
    "Grounding",
    "Journaling",
    "Gratitude",
    "Reframing",
    "Mindfulness",
    "Stress management",
)


@dataclass(frozen=True)
class WellnessActivity:
    """One self-guided activity."""

    id: str
    title: str
    category: str
    purpose: str
    steps: tuple[str, ...]
    duration_minutes: int
    caution: str


ACTIVITIES: tuple[WellnessActivity, ...] = (
    WellnessActivity(
        id="breathing-478",
        title="4-7-8 breathing",
        category="Breathing",
        purpose="Slow a fast, anxious breathing rhythm by making the exhale longer than the inhale.",
        steps=(
            "Sit comfortably and let your shoulders drop.",
            "Breathe in quietly through your nose for four counts.",
            "Hold gently for seven counts, without straining.",
            "Breathe out slowly through your mouth for eight counts.",
            "Repeat for three to four cycles, then return to normal breathing.",
        ),
        duration_minutes=3,
        caution="Skip or shorten this if you feel dizzy or breathless; normal breathing is always an option.",
    ),
    WellnessActivity(
        id="breathing-box",
        title="Box breathing",
        category="Breathing",
        purpose="Give your attention a simple, even rhythm when thoughts feel scattered.",
        steps=(
            "Sit upright and place both feet on the floor.",
            "Breathe in for four counts.",
            "Hold for four counts.",
            "Breathe out for four counts.",
            "Hold for four counts, then repeat four times.",
        ),
        duration_minutes=3,
        caution="Let the counts stay comfortable rather than forcing a deep breath.",
    ),
    WellnessActivity(
        id="grounding-54321",
        title="5-4-3-2-1 grounding",
        category="Grounding",
        purpose="Bring attention back to the present room when anxiety or memories pull you away.",
        steps=(
            "Name five things you can see around you.",
            "Name four things you can physically feel.",
            "Name three sounds you can hear.",
            "Name two scents you can notice, or two scents you like.",
            "Name one thing you can taste, then take one slow breath.",
        ),
        duration_minutes=5,
        caution="You can pause at any point or keep your eyes open; the aim is orientation, not relaxation.",
    ),
    WellnessActivity(
        id="grounding-object",
        title="Orient with a safe object",
        category="Grounding",
        purpose="Use a ordinary physical object as an anchor when words feel hard.",
        steps=(
            "Choose something within reach, such as a cup, stone, or fabric.",
            "Notice its temperature, texture, weight, and edges.",
            "Describe it silently in three plain sentences.",
            "Look around the room and name where you are right now.",
        ),
        duration_minutes=2,
        caution="If an object brings up distress, put it down and choose something neutral.",
    ),
    WellnessActivity(
        id="journaling-emotions",
        title="Name the feeling underneath",
        category="Journaling",
        purpose="Turn a vague heaviness into words that are easier to respond to.",
        steps=(
            "Write one sentence about what happened, without judging it.",
            "List three feeling words that come close; it is fine if they conflict.",
            "Finish this line: 'Underneath that, I notice …'.",
            "Close by writing one small thing that would make the next hour slightly easier.",
        ),
        duration_minutes=8,
        caution="You can stop or skip any prompt; you never have to write about a difficult memory.",
    ),
    WellnessActivity(
        id="journaling-unsent",
        title="The letter you do not have to send",
        category="Journaling",
        purpose="Give an unresolved feeling a private outlet without needing a conversation.",
        steps=(
            "Decide who or what the letter is for, but do not address it to send.",
            "Write freely for five minutes without editing.",
            "Read one line back and notice what it points to.",
            "End with one need you can meet for yourself today.",
        ),
        duration_minutes=10,
        caution="This is private writing, not a confrontation plan; delete it afterwards if that feels safer.",
    ),
    WellnessActivity(
        id="gratitude-three",
        title="Three small good things",
        category="Gratitude",
        purpose="Notice small, real comforts without denying that the day is hard.",
        steps=(
            "Think of one thing that was slightly okay today.",
            "Think of one person, pet, or place that felt steady.",
            "Think of one small comfort your body noticed, such as warmth or water.",
            "Write each one down in a few words.",
        ),
        duration_minutes=4,
        caution="This is not a demand to feel grateful; if nothing comes, naming one neutral fact is enough.",
    ),
    WellnessActivity(
        id="reframing-evidence",
        title="Evidence check for a harsh thought",
        category="Reframing",
        purpose="Loosen a thought that feels like a fact by looking at what supports and softens it.",
        steps=(
            "Write the harsh thought in one sentence.",
            "List what you can observe that supports it.",
            "List what you can observe that does not fully fit.",
            "Write a fairer sentence that keeps the difficult part but leaves room for uncertainty.",
        ),
        duration_minutes=10,
        caution="Reframing is not forced positivity; if the thought is about safety or abuse, prioritize real-world support.",
    ),
    WellnessActivity(
        id="mindfulness-minute",
        title="One-minute mindful pause",
        category="Mindfulness",
        purpose="Practice noticing without needing to fix or change anything.",
        steps=(
            "Pause and feel where your body meets the chair or floor.",
            "Notice one breath without controlling it.",
            "Name what is present: a thought, a feeling, or a sensation.",
            "Let it be there for one more breath, then return to what you were doing.",
        ),
        duration_minutes=1,
        caution="If sitting still feels uncomfortable, do this while walking or standing.",
    ),
    WellnessActivity(
        id="stress-one-boundary",
        title="Find one boundary",
        category="Stress management",
        purpose="Reduce a sense of overload by identifying one small limit you can protect.",
        steps=(
            "List the three demands taking up the most energy.",
            "Circle the one that is most within your control today.",
            "Write one sentence that names a limit, such as 'I will stop at 6pm'.",
            "Decide the smallest action that protects that limit.",
        ),
        duration_minutes=8,
        caution="Some demands need practical help or professional advice; a boundary is a small step, not a full solution.",
    ),
    WellnessActivity(
        id="stress-body-release",
        title="Release one held area",
        category="Stress management",
        purpose="Notice and gently soften one place where tension has gathered.",
        steps=(
            "Scan from your jaw to your shoulders to your hands.",
            "Pick one area that feels tight.",
            "Breathe out and let that area soften by about five percent.",
            "Roll your shoulders slowly and return to your day.",
        ),
        duration_minutes=2,
        caution="Do not force a stretch or push through pain.",
    ),
)

_BY_ID = {activity.id: activity for activity in ACTIVITIES}

_EMOTION_CATEGORIES: dict[str, tuple[str, ...]] = {
    "anxiety": ("Breathing", "Grounding", "Mindfulness"),
    "fear": ("Grounding", "Breathing", "Mindfulness"),
    "stress": ("Breathing", "Stress management", "Mindfulness"),
    "anger": ("Breathing", "Reframing", "Stress management"),
    "frustration": ("Breathing", "Reframing", "Stress management"),
    "sadness": ("Gratitude", "Journaling", "Grounding"),
    "loneliness": ("Gratitude", "Journaling", "Grounding"),
    "happiness": ("Gratitude", "Journaling", "Mindfulness"),
    "neutrality": ("Mindfulness", "Journaling", "Breathing"),
    "mixed": ("Breathing", "Grounding", "Journaling"),
}


def get_activity(activity_id: str) -> WellnessActivity | None:
    """Look up an activity by id."""
    return _BY_ID.get(activity_id)


def activities_for_emotion(emotion: str) -> tuple[WellnessActivity, ...]:
    """Suggest a few activities that fit an emotion label.

    Suggestions are optional; an unknown label gets a gentle, general set.
    """
    categories = _EMOTION_CATEGORIES.get(emotion.lower())
    if not categories:
        categories = ("Grounding", "Breathing", "Journaling")
    return tuple(
        activity for activity in ACTIVITIES if activity.category in categories
    )[:4]
