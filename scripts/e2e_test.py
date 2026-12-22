"""CLI entrypoint for the AetherGate pytest e2e suite."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Run marked e2e tests; skip automatically without Docker."""
    import pytest

    return int(
        pytest.main(
            [
                "-m",
                "e2e",
                str(ROOT / "tests" / "e2e"),
                "-q",
            ]
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
