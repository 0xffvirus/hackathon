"""Shared fixtures: paths into the demo and a freshly planted practice run."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parent.parent
CONFIG = DEMO / "config.json"
SOURCE = DEMO / "data" / "source" / "dsit-jan-2026.csv"


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def planted(tmp_path: Path):
    """Factory: plant a practice set (and optionally run match) in a fresh directory."""
    from recon import match, plant

    def make(seed: int = 7, rows: int = 20, matched: bool = True) -> Path:
        d = tmp_path / f"run-{seed}-{rows}"
        assert plant.run(d, source=SOURCE, rows=rows, seed=seed, config_path=CONFIG) == 0
        if matched:
            assert match.run(d, config_path=CONFIG) == 0
        return d

    return make
