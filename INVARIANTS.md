# Invariants, proofs, and counterexamples

This file records the invariants the game relies on, how each is justified
(proof sketch, bounded property test against an independent oracle, or a
counterexample that was fixed), and the assumptions that remain.

Run the verification with:

```
python3 -m unittest discover test
```

The property suite in `test/test_properties.py` contains:

- an independent, deliberately slow rules oracle (`oracle_pseudo`,
  `oracle_attacked`, `oracle_legal_moves`) written directly from the rules,
  compared against `Board` on seeded random valid positions;
- a plain full-width minimax oracle compared against the alpha-beta search;
- state-machine playouts with undo/redo, history checks, and result checks;
- rendering smoke tests and Web-style coordinate round-trips.

## Defects found and fixed while auditing invariants

### 1. Flying-general capture into a defended palace was accepted

`is_attacked()` ignored enemy advisors, elephants, and adjacent generals. That
is safe while the target is always the opposing general in its own palace, but
a flying-general capture lands the capturing general on the enemy general's
square — inside the enemy palace, where an advisor (or another defending
piece) can attack it.

Counterexample found by `test_legal_moves_match_independent_oracle`:

```
Green general at (0, 5), Purple general at (7, 5), Purple advisor at (8, 4)
```

The engine allowed Green `(0, 5) -> (7, 5)` (capturing the general) even though
the Purple advisor on `(8, 4)` defends `(7, 5)`. Fixed by teaching
`is_attacked()` about advisors, elephants with blocked eyes, and adjacent
generals inside their own palace, and by making the flying-general attack
depend on the target actually being the rival general. Regression test:
`test_flying_general_capture_into_defended_palace_is_illegal`.

### 2. Snapshot/history one-to-one invariant broke after 200 plies

Snapshots stored a copy of the whole history and were capped at 200 entries,
so after move 201 `len(history) == 201` while `len(snapshots) == 200`.
Undo also had to restore history from the snapshot. Snapshots now store only
the board, turn, last move, clock, and repetition counts; `undo()` pops exactly
one history entry. The invariant is now:

```
len(snapshots) == min(len(history), 200)     (during normal play)
```

Property test: `test_random_games_undo_history_notation_and_termination`.

### 3. Sideways soldiers could make a game run forever

The 60-move draw clock resets whenever a soldier moves and no repetition rule
existed. Two soldiers that have crossed the river can alternate sideways moves
forever, so the clock never reaches 120 and the game has no result.

Concrete loop (`test_soldier_oscillation_counterexample_is_now_a_draw`):

```
Purple soldier (4, 0) <-> (4, 1)
Green  soldier (5, 8) <-> (5, 7)
```

Fixed by adding threefold repetition detection keyed by
`(board layout, side to move)`. Every legal game now terminates: the state
space is finite (at most 32 pieces on 90 squares with fixed types and sides),
so any infinite play repeats some state; the third occurrence ends the game as
a draw. Otherwise the 60-full-move clock reaches its limit.

### 4. Duplicate generals via `Board.place()` desynchronised the cache

Placing a second general of the same side left the old general on the grid
while `_generals` pointed to the new square. `place()` now removes the previous
general of that side; `Board(grid)` rejects duplicate generals with
`ValueError`. Property tests: `test_place_keeps_one_general_and_eval_consistent`
and `test_duplicate_generals_rejected_by_constructor`.

### 5. Board turned black after a move on macOS/Cocoa

Pre-rendered opaque surfaces (`_FRAME`, menu background, sidebar) were plain
`pygame.Surface` objects with semi-transparent scanlines blitted on top. On
Cocoa display surfaces those cached pixels kept alpha 0; the next translucent
FX blit (`_fx` with transparent pixels) then zeroed the destination RGB,
turning the board black until the window redrew direct-drawn elements. Found
by running the app under the real `cocoa` SDL driver (`get_at` showed alpha 0
and the background missing); fixed by creating cached opaque backgrounds as
`SRCALPHA` with alpha 255. Regression test:
`test_cached_surfaces_stay_opaque_on_alpha_aware_display` simulates an
alpha-aware destination surface.

### 6. Crash in SDL_ttf/HarfBuzz after restarting pygame in one process

Reported crash stack: `font_render -> TTF_Render_Internal -> hb_shape ->
hb_ft_get_nominal_glyphs -> FT_Get_Char_Index` with `EXC_BAD_ACCESS` at a tiny
address. Root cause: `Application.run()` called `pygame.quit()`, which tears
down SDL_ttf/FreeType, but module-level caches in `xiangqi/piece.py` and
`xiangqi/ui.py` still held `pygame.font.Font` objects (and cached surfaces)
from the previous pygame session. A second `Application` in the same process
reused those stale fonts; their `FT_Face` pointers were freed, so HarfBuzz
dereferenced garbage in `FT_Get_Char_Index`.

Reproduced deterministically by running two `Application.run()` sessions in one
process with the dummy driver (5/5 segfaults at ~0.75 s). Fixed by adding
`reset_caches()` to `piece.py`, `ui.py`, and `game.py` and calling them from
`Application._shutdown()` **before** `pygame.quit()`, with `run()` wrapped in
`try/finally`. Regression test: `test_run_loop_can_restart_in_same_process`
(subprocess so a future crash fails the test instead of killing the runner).
This is not a Mac hardware/OS problem; a normal single game session was
unaffected, but any repeated pygame lifecycle (tests/embedding/restart) hit it.

### 7. Regressions from the initial build, now covered by properties

| Earlier failure | Covering property / test |
| --- | --- |
| `NameError` for missing UI imports (e.g. `HORSE`) | `test_ui_surfaces_render_for_random_states` renders menu, HUD, game and both result cards |
| `pixel_to_board` called with a tuple instead of `x, y` | `test_coordinate_roundtrip_for_every_intersection` round-trips all 90 intersections |
| HUD undo button enabled with no snapshots | `test_hud_renders_in_both_modes` in `test/test_ui.py` (disabled before a move, enabled after) |
| Test assumed a cannon only moves forward; ignored horizontal quiet moves | independent `oracle_pseudo` compares every piece and square |
| Test blocker gave check to the wrong general | check detection compared with `oracle_attacked` across random positions |
| Capture notation always expected `×` without `+` | property test checks `entry["capture"]`, `entry["check"]`, and regex `+` suffix against `in_check` on random playouts |
| Selection allowed while animation was running | playout asserts `select()` is rejected before `update_effects()` finishes |
| Pinned piece / facing general rules | `test_generals_never_face_and_pinned_moves_are_illegal`; oracle legal-move comparison |
| Board black after a move on Cocoa | `test_cached_surfaces_stay_opaque_on_alpha_aware_display` |
| SDL_ttf/HarfBuzz segfault after pygame restart | `test_run_loop_can_restart_in_same_process` |

## Core invariants

Notation: `G` is the grid, `gen[side]` is `_generals[side]`, `S` is cached
`score`, `V(code, r, c)` is `PIECE_TABLE[code + 7][r][c]`.

**I1 — General uniqueness and cache consistency.**
`gen[side]` is either `None` or the unique square holding `side * GENERAL`;
there are never two generals of one side.

*Proof sketch.* True initially (each constructor path scans every square and
raises on a duplicate). `make_move` and `_revert` update `gen` only when a
general moves or is captured, and do so symmetrically. `place` clears the old
general of the same side before setting a new one. By induction over Board
operations the cache matches the grid. Checked in the push/pop and playout
property tests against a fresh `Board(G)`.

**I2 — Incremental evaluation equals full re-evaluation.**
`S == sum(V(G[r][c], r, c) for occupied cells)`.

*Proof sketch.* The constructor computes the sum. `make_move` adds the moved
piece's delta and subtracts the captured piece's value; `_revert` performs the
inverse operations. `place` removes the old contribution and adds the new one.
Fresh `Board(G)` recomputation is exactly the property oracle, so any cache
drift is detected in `test_push_pop_roundtrip_and_incremental_eval`.

**I3 — Push/pop inverse.**
If `captured = board.push(m, side)` is not `None`, then
`board.pop(m, captured)` restores `grid`, `score`, and `_generals` exactly. If
`push` returns `None`, the board is unchanged.

*Proof sketch.* `push` calls `make_move`, then checks the mover's general with
`is_attacked`; on failure it calls `_revert(m, captured)`, which is the exact
arithmetic inverse on the same three pieces of state. Tested on random
positions and pseudo moves.

**I4 — Legal moves = safe pseudo moves.**
`legal_moves(side)` is exactly the set of pseudo moves for which applying the
move leaves `side`'s general unattacked; `has_legal_moves` and
`legal_destinations` agree with it.

*Proof sketch.* `legal_moves`, `legal_destinations`, and `has_legal_moves` all
filter through `push`. Completeness and soundness of pseudo-move generation
are checked against the independent oracle on arbitrary domain-valid
positions (`test_pseudo_moves_match_independent_oracle`,
`test_legal_moves_match_independent_oracle`).

**I5 — Rotation/colour-swap symmetry.**
Let `R(G)[r][c] = -G[9-r][8-c]`. Then
`Board(R(G)).evaluate() == -Board(G).evaluate()`, checks swap sides, and legal
moves map by `(fr,fc,tr,tc) -> (9-fr,8-fc,9-tr,8-tc)`. This follows from the
piece-square tables being vertically mirrored for Green and horizontally
symmetric, and is property-tested (`test_rotation_and_side_swap_symmetry`).

**I6 — Generals never face and are never captured in legal play.**
After any sequence of legal moves both generals exist and never lie on the
same open file.

*Proof sketch.* The initial position blocks both files with soldiers. If a
move leaves the mover's general facing the opponent's general, the opponent's
general attacks it (flying-general rule in `is_attacked`), so the move is
rejected. Every legal move must leave the mover's general unattacked, hence
generals never face. A general could only be captured by a move into an
attacked general square; since the opponent's general is unattacked at the
start of each turn, no legal move can capture it. Tested in random playouts
(`test_random_playouts_never_reach_illegal_states`).

**I7 — Every game terminates.**
Finite state space + I6/I3 + threefold repetition + 60-full-move clock.
Once no capture or soldier move happens for 120 plies the game is a draw;
otherwise captures strictly reduce material and soldier moves are bounded
(only forward until the last rank, sideways moves are covered by repetition).
Formally, if play were infinite, some `(board, side)` state would repeat three
times and trigger the repetition draw.

**I8 — Result contract.**
`result()` is `None` iff both generals exist, the side to move has a legal
move, the halfmove clock is below the limit, and the current position has
occurred fewer than three times. Terminal reasons are:
`capture` (a general is missing), `checkmate` (no legal moves and in check),
`stalemate` (no legal moves and not in check — a loss in xiangqi), `repetition`,
or `draw` (clock limit). Checked in `_assert_result_contract` on random games
and on targeted positions (`test_halfmove_limit_draw_contract`,
`test_soldier_oscillation_counterexample_is_now_a_draw`).

**I9 — History, undo, and clock invariants.**
During normal play:

- history entries alternate sides, starting with Purple;
- `entry["capture"]` is true iff the move reduced total piece count by one;
- `entry["check"]` is true iff the resulting position checks the side to move;
- notation matches `^[a-i][0-9][–×][a-i][0-9]\+?$`;
- `halfmove_clock` is 0 after a capture or soldier move, otherwise the previous
  value plus one;
- `undo()` restores the exact pre-move state (board grid, evaluation, general
  cache, turn, history, last move, clock, repetition counts) and pops one
  snapshot; snapshots window is 200.

Checked as an invariant after every move, undo, and replay in
`test_random_games_undo_history_notation_and_termination`.

**I10 — Minimax/alpha-beta.**
On all tested positions (small random positions at depths 1–2), `minimax`
returns the same score as the unpruned reference minimax; the returned move is
always legal when one exists; the passed board is restored exactly. Mate
scores are `±(MATE - ply)` so shallower mates are preferred; capture of a
general on the last ply gives `±(MATE - ply - 1)`; a root with no legal moves
returns `±MATE`. `find_best_move` iterates depths 1..d, always completes depth
1, and may return the best move from the last completed depth when the time
budget expires. Tested in `TestMinimaxProperties`.

**I11 — AI threading/staleness.**
The search runs on a cloned board; the live `Game` is only mutated on the
main thread. `_cancel_ai` bumps a generation counter and cancels queued work;
`_update_ai` only applies a result when the generation, state, mode, turn and
legal-move checks all still hold. Verified by inspection and the headless flows in
`test/test_app.py` (AI reply, undo, AI moving first as Purple, game-over/menu
transitions).

**I12 — Rendering cache and coordinate invariants.**
Cached text, board-frame, scaled-piece, and scanline surfaces are only read or
blitted; scaling uses `smoothscale` into new surfaces. Cached opaque
backgrounds (board frame, menu background, sidebar, scanline-composited
surfaces) must use `SRCALPHA` with alpha 255: on alpha-aware displays such as
macOS/Cocoa, a plain `Surface` loses alpha when semi-transparent scanlines are
blitted onto it, and the next translucent FX blit then erases the board to
black. This was reproduced on Cocoa and is covered by
`test_cached_surfaces_stay_opaque_on_alpha_aware_display`.
`pixel_to_board(*board_point(r, c))` returns `(r, c)` for every intersection;
header/outside clicks return `None`. Checked by `TestRenderingProperties` and
the coordinate round-trip test.

**I13 — Saved records and replay.**
A saved record contains every move (side, notation, coordinates, capture and
check flags), the result, and the final grid. Saving and loading is a
round-trip (JSON-safe types only); malformed files are skipped by the browser
and rejected by `load_game`; replaying the stored moves on a fresh `Game`
reproduces the final grid and move history; replay is read-only and clamps
steps to `[0, len(moves)]`. Checked by `test/test_records.py`, including the
full application flow (save button, browser, replay stepping, back/Esc).

**I14 — Pygame lifecycle caches.**
Before `pygame.quit()`, all cached `pygame.font.Font` and `Surface` objects in
`piece`, `ui`, and `game` are dropped via `reset_caches()`; `Application.run`
uses `try/finally` so this happens even on errors. Consequently a new
`Application` may call `pygame.init()`/`pygame.font.init()` again in the same
process without touching freed SDL_ttf/FreeType state. Verified by
`test_run_loop_can_restart_in_same_process`.

## Counterexample to a broader `is_attacked` reading (not a bug)

`is_attacked(row, col, by_side)` means "`by_side` can capture a piece on that
square / check a general there", not "can move quietly to it".

- A cannon with no screen does **not** attack an empty square, even though it
  can move there (`test_is_attacked_counts_defended_palace_and_general_squares`).
- A flying general only attacks the opposing general on its file, not arbitrary
  empty squares along the file.
- The general-safety fast path used by `push` now includes advisor, elephant,
  and adjacent-general defences, so it is also correct for flying-general
  captures landing inside the opponent's palace.

## Explicit preconditions that are not enforced at runtime

- `Board.grid` is public for performance and tests; mutating it directly can
  desynchronise `_generals` and `score`. All engine code mutates via Board
  methods; property tests only use methods or fresh `Board(grid)` construction.
- `make_move(move)` expects the source square to contain a piece. `push` is
  only called on generated pseudo moves; invalid direct calls raise rather than
  corrupt state.
- `minimax`'s depth-limited evaluation is not a proof of optimal xiangqi play.
  The only claimed property is equivalence to full-width minimax on tested
  positions and legal move output.
- Threefold repetition is treated as a draw; official xiangqi perpetual-check
  and perpetual-chase adjudication is intentionally not modelled.
- CJK glyph rendering depends on a font with Chinese coverage; the code falls
  back through common system fonts and then to a default font.
