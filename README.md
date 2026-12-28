# Chinese Chess

A polished Chinese Chess (Xiangqi) game in Python with AI, built with Pygame and OOP.

## Features

- Full 10×9 Xiangqi rules: palaces, the flying-general rule, advisors, elephants (blocked eye, cannot cross the river), horses (blocked leg), chariots, cannons (capture over exactly one screen), and soldiers (sideways after crossing the river)
- Check, checkmate, and stalemate detection — in Xiangqi a stalemate is a loss for the side with no legal moves
- Two modes: local Player vs Player and Player vs AI (Easy / Medium / Hard)
- Pick your side vs AI: Purple or Green. Your chosen side is always shown at the bottom of the board in CPU mode. Purple plays the traditional Red role and always moves first; Green plays the traditional Black role
- Balatro-inspired arcade UI: chunky panels, bold outlined typography, candy palette, CRT scanlines, and candy-chip xiangqi pieces with Chinese characters
- Interactive menu, in-game control sidebar, move history, and game-over screen
- Smooth piece animations, capture particles, shockwaves, floating feedback, and confetti
- Synthesized sound effects (graceful fallback when audio is unavailable)
- Undo, restart, main-menu navigation, mute toggle, and AI thinking indicator
- AI uses minimax with alpha-beta pruning, capture-first move ordering, material + piece-square evaluation, iterative deepening with a time budget, and a background search thread so the UI stays responsive
- Draw after 60 full moves without a capture or soldier move, or after threefold repetition; checkmate or stalemate ends the game
- Save finished games to `saved_games/` as JSON records and replay/review them later from the Saved Games browser with step-by-step controls
- Fixed the Cocoa/retina display black-board rendering bug (cached backgrounds now keep opaque alpha when scanlines are composited)
- Performance: incrementally updated evaluation, cached text/piece/board surfaces, capture-first alpha-beta search with time-limited iterative deepening — board rendering dropped from ~2.0 ms to ~0.5 ms per frame in the headless benchmark, and typical depth-4 searches complete in tens of milliseconds (average ~70 ms, bounded by a 1 s budget)
- Verified by an independent rules oracle and seeded property tests — see [INVARIANTS.md](INVARIANTS.md) for proofs, property coverage, and found counterexamples

## Preview

[![Animated gameplay demo showing the menu, playing vs AI, capturing a piece, and the game-over screen](preview/demo.gif)](preview/demo.gif)

| Menu | Gameplay | Game Over |
| --- | --- | --- |
| ![Main menu with mode, difficulty, and side selection](preview/menu.png) | ![Gameplay with selected piece, valid moves, and sidebar HUD](preview/gameplay.png) | ![Game over screen with confetti, result buttons, and Save Game](preview/gameover.png) |

| Saved Games | Replay |
| --- | --- |
| ![Saved games browser](preview/saved_games.png) | ![Replay viewer with step controls and move history](preview/replay.png) |

## Installation and Usage

1. Clone the repository:

```
git clone https://github.com/hoainam1401/Chinese_Chess.git
cd Chinese_Chess
```

2. Install the required libraries:

```
pip install -r requirements.txt
```

3. Run the game:

- **Interactive menu** (recommended): `python main.py`
- **Player vs Player**: `python main.py pvp`
- **Player vs AI**: `python main.py cpu [depth] [purple|green]` (default depth 3, side purple)

Difficulty presets in the menu: Easy = depth 2, Medium = depth 3, Hard = depth 4. Depth controls how many plies the minimax search looks ahead; higher depth is stronger but slower. Purple always moves first; if you choose Green vs AI, the AI plays Purple and moves first, and the board is rotated so your Green side is at the bottom.

## How to Play

- Purple moves first against Green. Purple uses the traditional Red-side characters (帥仕相傌俥炮兵) and Green uses the Black-side characters (將士象馬車砲卒). In PvP Purple is at the bottom; vs AI your chosen side is at the bottom.
- Click one of your pieces, then click a highlighted point to move or capture.
- Gold ring: selected piece. Gold target halo + origin ring: last move.
- Green rings: legal quiet moves. Red rings: legal captures (capturing the enemy general or checkmating it wins).
- A pulsing red ring around a general means it is in check; the sidebar shows `CHECK!`. You must answer the check with a legal move.
- Generals stay in their 3×3 palaces and may not face each other on an open file. Advisors stay in the palace; elephants stay on their own side of the river and can be blocked at the eye; horses can be blocked at the leg; cannons need exactly one screen to capture; soldiers gain sideways moves after crossing the river.
- Win by checkmate, stalemate, or capturing the enemy general. The side with no legal moves loses. 60 full moves without a capture or soldier move is a draw, and so is a threefold repetition of the same position.
- Move history uses coordinates: files `a`–`i` from left to right, ranks `0`–`9` from Purple's home rank upward (`–` quiet move, `×` capture, `+` check).

## Saving and replaying games

- On the game-over screen click **Save Game** or press `S`. The complete game record (every move with its coordinates and notation, the result, and the final board) is written as a JSON file in `saved_games/` (created automatically and ignored by git).
- From the main menu click **Saved Games** or press `G` to open the saved-games browser. Select a game to open the read-only replay viewer.
- In the replay viewer use `←` / `→` to step one move, `Home` / `End` to jump to the start/end, or click First / Prev / Next / Last. Moves after the current step are dimmed; `Esc` returns to the saved-games list.
- Saved files are portable JSON: the matching `test/test_records.py` tests verify save/load round-trips, corruption handling, and that replaying the saved moves reproduces the final board.

## Controls

| Input | Action |
| --- | --- |
| Mouse click | Select/move pieces, navigate buttons |
| `U` / `Ctrl+Z` | Undo (in CPU mode reverts back to your turn) |
| `R` | Restart the current game |
| `M` | Toggle sound |
| `Esc` | Return to the main menu |
| `1` / `2` | Menu: choose PvP / PvAI |
| `3` / `4` / `5` | Menu: Easy / Medium / Hard (AI mode) |
| `C` | Menu: toggle Purple / Green side (AI mode) |
| `G` | Menu: open Saved Games |
| `Enter` / `Space` | Menu: start game; game over: play again |
| `S` (game over) | Save the finished game record |
| `←` / `→` / `Home` / `End` (replay) | Step through the saved game; `Esc` goes back |
| `Esc` (game over) | Back to the main menu |

## Testing

Run the full test suite:

```
python -m unittest discover test
```

Run a single test file:

```
python -m unittest test.test_board
```

Run the save/replay tests:

```
python -m unittest test.test_records
```

Run a single test:

```
python -m unittest test.test_game.TestGame.test_checkmate_move_ends_game
```

Run the property/invariant suite on its own:

```
python -m unittest test.test_properties
```

The tests use fixed seeds and require no extra packages. `test/test_properties.py` includes an independent rules oracle, a full-width minimax reference, random playouts, and rendered smoke tests. See [INVARIANTS.md](INVARIANTS.md) for the invariant proofs and the counterexamples found and fixed during the audit.

## Project Structure

```
xiangqi/                  # Core game logic and presentation
├── board.py              # Board state, rules, check/checkmate, incremental evaluation
├── game.py               # Game state, undo, repetition/draw logic, animations, rendering
├── piece.py              # Cached candy-chip piece rendering and CJK glyph fonts
├── constants.py          # Layout, palette, piece kinds, glyphs
├── effects.py            # Particles, shockwaves, floating text, confetti
├── sounds.py             # Synthesized sound effects with safe fallback
├── records.py            # Save/list/load finished-game JSON records
└── ui.py                 # Menu, sidebar HUD, saved-games browser, replay, result screen

minimax/                  # AI implementation
└── algorithm.py          # Minimax with alpha-beta pruning and iterative deepening

test/                     # Tests
├── test_board.py         # Rules and board tests
├── test_piece.py         # Piece and glyph tests
├── test_ai.py            # AI algorithm tests
├── test_game.py          # Game state, check/checkmate, undo, AI application
├── test_ui.py            # Menu, HUD, result screen rendering tests
├── test_properties.py    # Independent rules oracle, invariants, regression properties
├── test_records.py       # Save/load/replay record round-trips and app save flow
└── test_app.py           # Headless AI-loop, undo, and application-flow tests

main.py                   # Application state machine, menu/game loop, AI worker
INVARIANTS.md             # Invariants, proofs, found counterexamples
saved_games/              # Your saved game records (created on first save, git-ignored)
preview/                  # Screenshots and gameplay demo
```
