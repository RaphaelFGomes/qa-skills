"""skills/qa-setup/references/keys.md must mirror docs/configuration.md (standard library only)."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DOC = ROOT / "docs" / "configuration.md"
KEYS_DOC = ROOT / "skills" / "qa-setup" / "references" / "keys.md"


def sections(text):
    yaml_block = re.search(r"## Reference\n.*?```yaml\n(.*?)```", text, re.S).group(1)
    table = re.search(r"## Keys by skill\n\n(.*?)\n\n", text, re.S).group(1)
    return yaml_block, table


class KeysMirrorTest(unittest.TestCase):
    def test_reference_yaml_and_keys_table_match_the_repo_doc(self):
        doc_yaml, doc_table = sections(CONFIG_DOC.read_text(encoding="utf-8"))
        skill_yaml, skill_table = sections(KEYS_DOC.read_text(encoding="utf-8"))
        self.assertEqual(skill_yaml, doc_yaml, "copy the Reference YAML block into keys.md")
        self.assertEqual(skill_table, doc_table, "copy the Keys by skill table into keys.md")

    def test_every_skill_is_in_the_keys_table(self):
        _, table = sections(CONFIG_DOC.read_text(encoding="utf-8"))
        listed = set(re.findall(r"^\| `([a-z0-9-]+)` \|", table, re.M))
        skills = {d.name for d in (ROOT / "skills").iterdir() if (d / "SKILL.md").is_file()}
        self.assertEqual(skills - listed - {"qa-setup"}, set(), "add these skills to Keys by skill")


if __name__ == "__main__":
    unittest.main()
