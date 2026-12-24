import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from motion_uploader import KURAL_NUMBERS, IST, parse_youtube_metadata, release_slots
from utils import NonRetryableError


class MotionUploaderTests(unittest.TestCase):
    def test_extracts_only_youtube_metadata_and_hashtags(self):
        source = """YOUTUBE
Title: Thirukkural 3 | Chapter 1

Description:
An English description.

#Thirukkural #Kural3


INSTAGRAM
Instagram-only copy.
"""
        metadata = parse_youtube_metadata(source)
        self.assertEqual(metadata["title"], "Thirukkural 3 | Chapter 1")
        self.assertIn("An English description.", metadata["description"])
        self.assertNotIn("Instagram-only copy.", metadata["description"])
        self.assertEqual(metadata["tags"], ["Thirukkural", "Kural3"])

    def test_rejects_tamil_in_youtube_metadata(self):
        source = """YOUTUBE
Title: Thirukkural 3

Description:
Tamil: கடவுள் வாழ்த்து

#Kural3

INSTAGRAM
"""
        with self.assertRaises(NonRetryableError):
            parse_youtube_metadata(source)

    def test_schedules_remaining_kurals_across_the_ist_window(self):
        now = datetime(2026, 1, 1, 8, 0, tzinfo=IST)
        slots = release_slots(now=now)
        self.assertEqual(tuple(map(int, slots)), KURAL_NUMBERS)
        local_slots = [
            datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(IST)
            for value in slots.values()
        ]
        self.assertEqual(local_slots[0], datetime(2026, 1, 2, 11, 0, tzinfo=IST))
        self.assertEqual(local_slots[-1], datetime(2026, 1, 2, 17, 0, tzinfo=IST))
        self.assertTrue(all(b - a >= timedelta(minutes=45)
                            for a, b in zip(local_slots, local_slots[1:])))
        self.assertGreaterEqual(local_slots[0], now + timedelta(hours=24))

    def test_schedules_a_remaining_subset_from_the_start_of_the_window(self):
        slots = release_slots((4, 5, 6, 7, 8, 9, 10),
                              now=datetime(2026, 1, 1, 8, 0, tzinfo=IST))
        local_slots = [
            datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(IST)
            for value in slots.values()
        ]
        self.assertEqual(tuple(map(int, slots)), (4, 5, 6, 7, 8, 9, 10))
        self.assertEqual(local_slots[0], datetime(2026, 1, 2, 11, 0, tzinfo=IST))
        self.assertEqual(local_slots[-1], datetime(2026, 1, 2, 17, 0, tzinfo=IST))


if __name__ == "__main__":
    unittest.main()
