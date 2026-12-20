"""Check the study schedule's day sequence and implementation references."""

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = (
    "Objective",
    "Time",
    "Technologies",
    "Files to inspect",
    "Implementation exercise",
    "Commands and tests",
    "Expected output",
    "Learning objective",
    "Definition of done",
)


def verify_plan(root: Path) -> list[str]:
    """Return structural errors without executing study commands."""
    text = (root / "docs/DAILY_PLAN.md").read_text()
    parts = re.split(r"^## Day (\d+) — ", text, flags=re.MULTILINE)
    days = [int(n) for n in parts[1::2]]
    errors = []
    if days != list(range(1, 91)):
        errors.append("days must appear exactly once in order from 1 to 90")
    for day, section in zip(days, parts[2::2]):
        for field in FIELDS:
            if not re.search(rf"^\*\*{re.escape(field)}\*\* —\s+\S", section, re.M):
                errors.append(f"day {day}: missing {field}")
        files = re.search(r"^\*\*Files to inspect\*\* — (.*)$", section, re.M)
        if files:
            for name in re.findall(r"`([^`]+)`", files[1]):
                path = (root / name).resolve()
                if not path.is_relative_to(root.resolve()) or not path.is_file():
                    errors.append(f"day {day}: missing or external file {name}")
        commands = re.search(r"^\*\*Commands and tests\*\* — (.*)$", section, re.M)
        if commands:
            for name in re.findall(r"pytest -q (tests/[^\s`]+)", commands[1]):
                if not (root / name).is_file():
                    errors.append(f"day {day}: missing test {name}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    errors = verify_plan(args.root)
    if errors:
        print("\n".join(errors))
        raise SystemExit(1)
    print("90-day schedule structure and file references passed")


if __name__ == "__main__":
    main()
