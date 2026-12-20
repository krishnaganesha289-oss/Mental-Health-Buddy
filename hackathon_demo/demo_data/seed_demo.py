"""Seed the isolated hackathon demo database with safe, fictional data.

The real application database (data/mental_health_buddy.db) is never touched.
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path(__file__).resolve().parent / "mental_health_buddy.db"
sys.path.insert(0, str(ROOT))
os.environ["MHB_DB_PATH"] = str(DB_PATH)

from database.db import Database  # noqa: E402
from modules.journal import save_entry  # noqa: E402
from modules.memory import add_memory, set_memory_consent  # noqa: E402
from modules.mood_tracker import save_checkin  # noqa: E402
from modules.profile import save_profile  # noqa: E402

db = Database(DB_PATH)
db.initialize()

# Start from a clean demo database only.
db.clear_all_user_data()

profile = {
    "display_name": "Aarav",
    "preferred_language": "English",
    "communication_style": "Gentle and supportive",
    "encouragement_style": "Warm and practical",
    "interests": ["music", "technology", "art"],
    "hobbies": ["reading", "walking"],
    "goals": ["sleep better", "manage stress"],
    "favorite_activities": ["listening to music", "going for a walk", "journaling"],
    "topics_enjoy": ["books", "personal growth"],
    "wellness_goals": ["feel calmer", "keep a steady routine"],
    "dislikes": ["unsolicited advice"],
    "bio": "I am using this app to build a steadier evening routine.",
    "onboarding_complete": True,
}
save_profile(db, profile)

today = date.today()
rows = [
    (22, 5, 7, 6.5, 3, ["anxiety", "stress"], "A busy week; my mind kept jumping between tasks."),
    (21, 6, 6, 7.0, 3, ["stress"], "Ate lunch away from my desk, which helped a little."),
    (20, 4, 8, 5.5, 2, ["anxiety", "stress"], "Slept badly and felt behind all day."),
    (19, 6, 6, 7.0, 4, ["neutrality"], "Cleared one small task and felt lighter."),
    (18, 7, 5, 7.5, 4, ["happiness", "neutrality"], "A short walk after work."),
    (17, 8, 4, 8.0, 5, ["happiness"], "Good conversation with a friend."),
    (16, 7, 5, 7.0, 4, ["neutrality"], "Ordinary day, steady enough."),
    (15, 5, 7, 6.0, 3, ["anxiety", "loneliness"], "Quiet evening, missing company."),
    (14, 6, 6, 6.5, 3, ["stress"], "Too many open tabs in my head."),
    (13, 7, 5, 7.0, 4, ["neutrality"], "Listened to an album while cooking."),
    (12, 8, 3, 8.0, 5, ["happiness"], "Slept well and woke up clear-headed."),
    (11, 6, 7, 5.5, 2, ["stress"], "A deadline moved and I felt the pressure."),
    (10, 5, 8, 5.0, 2, ["anxiety", "sadness"], "Wrote in the journal instead of scrolling."),
    (9, 6, 6, 6.0, 3, ["stress"], "Took a proper lunch break."),
    (8, 7, 5, 7.0, 4, ["neutrality"], "A quiet morning with tea and a book."),
    (7, 8, 4, 7.5, 4, ["happiness"], "Finished something I had been avoiding."),
    (6, 6, 6, 6.5, 3, ["stress"], "Presentation nerves showed up early."),
    (5, 7, 5, 7.0, 4, ["neutrality"], "Breathed through the nervous moment."),
    (4, 8, 3, 8.0, 5, ["happiness"], "A good sleep and a clear plan for the day."),
    (3, 7, 4, 7.5, 4, ["neutrality"], "Kept the evening slow."),
    (2, 6, 5, 7.0, 3, ["stress"], "A lot of small decisions."),
    (1, 8, 3, 7.5, 4, ["happiness", "neutrality"], "Walked by the lake and felt present."),
]
for days_ago, score, stress, sleep, quality, emotions, note in rows:
    save_checkin(
        db,
        score,
        note,
        stress_level=stress,
        sleep_hours=sleep,
        sleep_quality=quality,
        emotions=emotions,
        entry_date=today - timedelta(days=days_ago),
    )

save_entry(
    db,
    today - timedelta(days=10),
    "A heavy afternoon",
    "I kept replaying a conversation from the morning and imagining the worst version of it. "
    "After a few minutes of slow breathing, the thought loosened a little. I am trying to let "
    "the day be imperfect without turning it into a verdict about me.",
    ["anxiety", "sadness"],
)
save_entry(
    db,
    today - timedelta(days=5),
    "Small win",
    "I finished the task I had been avoiding for days. It took less time than the worry did. "
    "I want to remember that starting is often the hardest part.",
    ["happiness", "neutrality"],
)
save_entry(
    db,
    today - timedelta(days=2),
    "Evening walk",
    "Took a walk with no headphones and noticed the light changing. Nothing dramatic, just a "
    "quieter hour. I came home feeling more like myself.",
    ["neutrality"],
)

set_memory_consent(db, True)
add_memory(db, "Short breathing exercises help me settle before stressful meetings.", "coping")
add_memory(db, "I enjoy evening walks with instrumental music.", "preference")
add_memory(db, "I want to keep a steadier sleep routine on weekdays.", "goal")

db.add_thought_reframing(
    "Before a team presentation, I noticed my shoulders were tense.",
    "I am going to freeze and everyone will think I am unprepared.",
    "anxious",
    7,
    "I have presented before and prepared my notes.",
    "I know the material, and this group has been supportive. A pause is not a failure.",
    ["catastrophizing", "mind reading"],
    "I may feel nervous and still give a clear presentation. I can pause, breathe, and continue.",
    "somewhat",
    "Pausing felt awkward for a second, then it passed.",
)

print("Demo database ready at", DB_PATH)
print("moods:", db.mood_count())
print("journal:", db.journal_count())
print("memories:", len(db.get_memories(100)))
print("profile:", db.get_user_profile()["display_name"])
