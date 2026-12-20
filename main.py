
"""
Entry point for FLAPPY BIRD AI – Smart Flight.
Browser-compatible entry point using PyGBag.
"""

import asyncio
import pygame

from game.game_engine import GameEngine


async def main():
    pygame.init()

    engine = GameEngine(headless=False)

    try:
        await engine.run()
    finally:
        pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())

