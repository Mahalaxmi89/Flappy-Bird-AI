"""
Entry point for FLAPPY BIRD AI – Smart Flight.
"""

from __future__ import annotations

from game.game_engine import GameEngine


def main() -> None:
    """Launch the game window and run the main event loop."""
    engine = GameEngine(headless=False)
    engine.run()


if __name__ == "__main__":
    main()
