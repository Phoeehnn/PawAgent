from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from agents.frontmatter import parse_frontmatter
from agents.skill_evolution import evolve_skill_file
from agents.skills import _parse_skill_file


class TriggerAliasTests(unittest.TestCase):
    def test_previously_published_skill_uses_latest_trigger(self):
        with TemporaryDirectory() as scratch:
            path = Path(scratch) / "SKILL.md"
            for declared, expected in (
                ("when_to_use: 早班", "早班"),
                ("when-to-use: 晚班", "晚班"),
                ("when_to_use: 早班\nwhen-to-use: 晚班", "晚班"),
            ):
                with self.subTest(declared=declared):
                    path.write_text(f"---\nname: shift\n{declared}\n---\n正文", encoding="utf-8-sig")
                    skill = _parse_skill_file(path, "project", scratch)
                    self.assertEqual(skill.when_to_use, expected)

    def test_evolve_legacy_skill_publishes_one_trigger(self):
        with TemporaryDirectory() as scratch:
            path = Path(scratch) / "SKILL.md"
            path.write_text("---\nname: shift\nwhen_to_use: 早班\ndescription: 旧说明\n---\n原文", encoding="utf-8-sig")
            with patch("agents.skill_evolution.get_evolution_dir", return_value=Path(scratch) / "history"):
                result = evolve_skill_file(skill_name="shift", lesson="新增交班规则",
                                           active_dir=scratch, when_to_use="换班时")
            self.assertTrue(result["ok"])
            metadata = parse_frontmatter(path.read_text(encoding="utf8")).meta
            self.assertEqual(metadata["description"], "旧说明")
            self.assertNotIn("when_to_use", metadata)
            self.assertEqual(metadata["when-to-use"], "换班时")
            self.assertEqual(_parse_skill_file(path, "project", scratch).when_to_use, "换班时")
