import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import start  # noqa: E402

MAIN = "a3ad524ee36d14d3e0ddcc7ad0d76085be62809b"
OTHER = "e0eae24934ff72e3b0c2f1d9a8b7c6d5e4f3a2b1"
ADVERTISEMENT = (
    b"001e# service=git-upload-pack\n"
    b"00000159" + MAIN.encode() + b" HEAD\0multi_ack symref=HEAD:refs/heads/main agent=git/github\n"
    b"003f" + OTHER.encode() + b" refs/heads/cursor/some-branch\n"
    b"003d" + MAIN.encode() + b" refs/heads/main\n"
    b"0000"
)


class ParseRefTest(unittest.TestCase):
    def test_finds_the_branch(self) -> None:
        self.assertEqual(start.parse_ref(ADVERTISEMENT, "refs/heads/main"), MAIN)
        self.assertEqual(start.parse_ref(ADVERTISEMENT, "refs/heads/cursor/some-branch"), OTHER)

    def test_missing_branch(self) -> None:
        with self.assertRaises(ValueError):
            start.parse_ref(ADVERTISEMENT, "refs/heads/nope")


if __name__ == "__main__":
    unittest.main()
