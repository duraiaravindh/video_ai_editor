import unittest

from render import SOURCE, parse_script


class LongFormScriptTests(unittest.TestCase):
    def test_episode_parses_all_scenes_with_subtitles(self):
        title, segments = parse_script(SOURCE.read_text(encoding="utf-8"))

        self.assertIn("The Travelers", title)
        self.assertEqual({segment["scene"] for segment in segments}, {1, 2, 3, 4, 5})
        self.assertEqual(len(segments), 22)
        self.assertTrue(all(segment["tamil"] and segment["english"] for segment in segments))
        self.assertTrue(all(segment["speaker"] in {"Narrator", "Paranjothi", "Naganandi"}
                            for segment in segments))

    def test_scene_shots_are_ordered_per_scene(self):
        _, segments = parse_script(SOURCE.read_text(encoding="utf-8"))
        for scene in {segment["scene"] for segment in segments}:
            shots = [segment["shot"] for segment in segments if segment["scene"] == scene]
            self.assertEqual(shots, list(range(len(shots))))


if __name__ == "__main__":
    unittest.main()
