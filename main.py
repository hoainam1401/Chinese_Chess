import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pygame

from minimax.algorithm import find_best_move
from xiangqi import game as game_module, piece as piece_module, records, ui as ui_module
from xiangqi.constants import BOARD_WIDTH, GREEN, HEIGHT, PURPLE, WIDTH
from xiangqi.game import Game
from xiangqi.sounds import SoundManager
from xiangqi.ui import HUD, Menu, ReplayScreen, ResultScreen, SavedGamesScreen

FPS, AI_TIME_LIMITS = 60, {2: 0.2, 3: 0.5, 4: 1.0}


class Application:
    def __init__(self, start_mode=None, start_depth=3, start_side=PURPLE):
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        pygame.font.init()
        self.win = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Chinese Chess")
        self.clock, self.sounds = pygame.time.Clock(), SoundManager()
        self.menu, self.hud, self.result_screen = Menu(self.sounds), HUD(self.sounds), ResultScreen()
        self.saved_screen, self.replay_screen = SavedGamesScreen(), ReplayScreen()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.state, self.mode, self.depth, self.dt = "menu", "pvp", 3, 0.0
        self.human_side, self.ai_side = start_side, -start_side
        self.game = self.ai_future = None
        self.replay_record = self.replay_game = None
        self.replay_step = 0
        self.ai_started_at, self.ai_generation, self.ai_gen, self.running = 0.0, 0, 0, True
        if start_mode is not None:
            self.start_game(start_mode, start_depth, start_side)

    # ------------------------------------------------------------- game flow
    def start_game(self, mode, depth, human_side=PURPLE):
        self._cancel_ai()
        self.mode, self.depth = mode, depth
        self.human_side = human_side if mode == "cpu" else PURPLE
        self.ai_side = -self.human_side
        self.menu.mode, self.menu.depth = mode, depth
        if mode == "cpu":
            self.menu.side = self.human_side
        self.game = Game(self.win, self.sounds, bottom_side=self.human_side)
        self.state, self.ai_future = "playing", None
        self.result_screen.hide()

    def _go_menu(self):
        self._cancel_ai()
        self.result_screen.hide()
        self.state, self.game, self.ai_future = "menu", None, None
        self.replay_record = self.replay_game = None
        self.replay_step = 0

    def _save_current_game(self):
        result = self.result_screen.result
        if self.game is None or result is None:
            return None
        record = records.build_record(self.game, self.mode, self.depth, self.human_side, result)
        try:
            path = records.save_game(record)
        except OSError as exc:
            self.result_screen.mark_saved(f"Could not save: {exc}", ok=False)
            return None
        self.result_screen.mark_saved(f"Saved: {path.name}")
        if self.sounds:
            self.sounds.play("click")
        return path

    def _open_saved(self):
        self._cancel_ai()
        self.result_screen.hide()
        self.saved_screen.show(records.list_games())
        self.replay_record = self.replay_game = None
        self.replay_step = 0
        self.state = "saved"

    def _set_replay_step(self, step):
        moves = self.replay_record.get("moves", []) if self.replay_record else []
        target = max(0, min(int(step), len(moves)))
        bottom_side = (self.replay_record.get("human_side", PURPLE)
                       if self.replay_record and self.replay_record.get("mode") == "cpu" else PURPLE)
        game, applied = Game(self.win, None, bottom_side=bottom_side), 0
        for entry in moves[:target]:
            move = entry.get("move")
            if not (isinstance(move, list) and len(move) == 4 and game.ai_move(tuple(move))):
                break
            game.move_anim = None
            game.particles.clear()
            game.shockwaves.clear()
            game.floating_texts.clear()
            game.message, game.message_time = "", 0.0
            applied += 1
        self.replay_game, self.replay_step = game, applied

    def _open_replay(self, record):
        self.replay_record = record
        self.replay_screen.show()
        self._set_replay_step(len(record.get("moves", [])))
        self.state = "replay"

    def _apply_replay_action(self, action):
        if action is None:
            return
        if action == "back":
            if self.sounds:
                self.sounds.play("click")
            self._open_saved()
            return
        total = len(self.replay_record.get("moves", []))
        step = self.replay_step
        target = {"prev": step - 1, "next": step + 1, "first": 0, "last": total}.get(action)
        if target is None:
            return
        target = max(0, min(total, target))
        if target != step:
            if self.sounds:
                self.sounds.play("click")
            self._set_replay_step(target)

    def _cancel_ai(self):
        self.ai_generation += 1
        self.ai_gen, self.ai_future = self.ai_generation, None
        try:
            self.executor.shutdown(wait=False, cancel_futures=True)
        except TypeError:  # pragma: no cover - older Python
            self.executor.shutdown(wait=False)
        self.executor = ThreadPoolExecutor(max_workers=1)

    def _finish_game(self, result):
        self._cancel_ai()
        self.ai_future, self.state = None, "game_over"
        self.result_screen.show(result, len(self.game.history))
        if self.sounds and not result.get("is_draw"):
            self.sounds.play("win")

    def _undo(self):
        if self.game is None or not self.game.snapshots:
            return
        self._cancel_ai()
        self.ai_future = None
        self.game.undo()
        while self.mode == "cpu" and self.game.snapshots and self.game.turn != self.human_side:
            self.game.undo()
        self.result_screen.hide()
        self.state = "playing"

    # ------------------------------------------------------------- AI driver
    def _update_ai(self):
        game = self.game
        if self.mode != "cpu" or self.state != "playing" or game.turn != self.ai_side:
            return
        if game.result() is not None or game.is_animating():
            return
        if self.ai_future is None:
            self.ai_generation += 1
            self.ai_gen, self.ai_started_at = self.ai_generation, time.monotonic()
            self.ai_future = self.executor.submit(
                find_best_move, game.board.clone(), self.ai_side, self.depth,
                AI_TIME_LIMITS.get(self.depth, 1.0))
        elif self.ai_future.done() and time.monotonic() - self.ai_started_at >= 0.18:
            future, self.ai_future = self.ai_future, None
            try:
                move = future.result()[1]
            except Exception:
                move = None
            if (self.ai_gen == self.ai_generation and self.state == "playing"
                    and self.mode == "cpu" and self.game.turn == self.ai_side):
                legal = self.game.board.legal_moves(self.ai_side)
                if move not in legal:
                    move = legal[0] if legal else None
                if move is not None:
                    self.game.ai_move(move)

    # ----------------------------------------------------------------- events
    def _process_menu(self, events):
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
                self.sounds.toggle_mute()
                continue
            action = self.menu.handle_event(event)
            if action and action[0] == "start":
                if self.sounds:
                    self.sounds.play("click")
                self.start_game(action[1], action[2], action[3])
            elif action and action[0] == "saved":
                if self.sounds:
                    self.sounds.play("click")
                self._open_saved()

    def _process_playing(self, events):
        game = self.game
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return self._go_menu()
                if event.key == pygame.K_r:
                    if self.sounds:
                        self.sounds.play("click")
                    return self.start_game(self.mode, self.depth, self.human_side)
                if event.key == pygame.K_m:
                    self.sounds.toggle_mute()
                elif event.key == pygame.K_u or (event.key == pygame.K_z and event.mod & pygame.KMOD_CTRL):
                    self._undo()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if event.pos[0] < BOARD_WIDTH:
                    if not (game.is_animating() or game.result() is not None
                            or (self.mode == "cpu" and game.turn == self.ai_side)):
                        cell = game.cell_at(*event.pos)
                        if cell is not None:
                            game.select(*cell)
                else:
                    action = self.hud.button_action(event.pos, game)
                    if action == "undo":
                        self._undo()
                    elif action in ("restart", "menu", "mute"):
                        if action != "mute" and self.sounds:
                            self.sounds.play("click")
                        if action == "restart":
                            self.start_game(self.mode, self.depth, self.human_side)
                        elif action == "menu":
                            self._go_menu()
                        else:
                            self.sounds.toggle_mute()
                    if self.state != "playing":
                        return

    def _process_saved(self, events):
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                return
            action = self.saved_screen.handle_event(event)
            if action == "back":
                if self.sounds:
                    self.sounds.play("click")
                self._go_menu()
                return
            if isinstance(action, tuple) and action[0] == "open":
                if self.sounds:
                    self.sounds.play("click")
                self._open_replay(action[1])
                return

    def _process_replay(self, events):
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                return
            total = len(self.replay_record.get("moves", [])) if self.replay_record else 0
            self._apply_replay_action(self.replay_screen.handle_event(event, self.replay_step, total))
            if self.state != "replay":
                return

    def _process_game_over(self, events):
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                return
            action = self.result_screen.handle_event(event)
            if action == "save":
                self._save_current_game()
                continue
            if action in ("play_again", "menu"):
                if self.sounds:
                    self.sounds.play("click")
                if action == "play_again":
                    self.start_game(self.mode, self.depth, self.human_side)
                else:
                    self._go_menu()
                return

    # ------------------------------------------------------------------- loop
    def _render(self, mouse_pos):
        if self.state == "menu":
            self.menu.update(self.dt, mouse_pos)
            self.menu.draw(self.win, mouse_pos)
        elif self.state == "saved":
            self.saved_screen.update(self.dt, mouse_pos)
            self.saved_screen.draw(self.win, mouse_pos)
        elif self.state == "replay":
            total = len(self.replay_record.get("moves", [])) if self.replay_record else 0
            self.replay_game.update_effects(self.dt)
            self.replay_game.draw(self.win, mouse_pos)
            self.replay_screen.update(self.dt, mouse_pos, self.replay_step, total)
            self.replay_screen.draw(self.win, self.replay_record, self.replay_step, total, mouse_pos)
        else:
            thinking = (self.state == "playing" and self.mode == "cpu"
                        and self.game.turn == self.ai_side and self.game.result() is None)
            self.hud.update(self.dt, mouse_pos, self.game)
            if self.state == "game_over":
                self.result_screen.update(self.dt, mouse_pos)
                self.game.update_effects(self.dt)
            self.game.draw(self.win, mouse_pos, ai_thinking=thinking, ai_depth=self.depth, ai_color=self.ai_side)
            self.hud.draw(self.win, self.game, self.mode, self.depth, mouse_pos,
                          ai_thinking=thinking, ai_depth=self.depth, human_side=self.human_side)
            if self.state == "game_over":
                self.result_screen.draw(self.win, mouse_pos)
        pygame.display.flip()

    def _shutdown(self):
        """Tear down pygame safely, clearing cached Font/Surface objects first.

        pygame.quit() destroys the SDL_ttf/FreeType state; any cached Font
        object reused after a later pygame.init() points at a freed FT_Face
        and crashes SDL_ttf/HarfBuzz.
        """
        try:
            self.executor.shutdown(wait=False, cancel_futures=True)
        except TypeError:  # pragma: no cover
            self.executor.shutdown(wait=False)
        piece_module.reset_caches()
        ui_module.reset_caches()
        game_module.reset_caches()
        pygame.quit()

    def run(self):
        try:
            while self.running:
                self.dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
                mouse_pos, events = pygame.mouse.get_pos(), pygame.event.get()
                if self.state == "menu":
                    self._process_menu(events)
                elif self.state == "playing":
                    self._process_playing(events)
                    if self.state == "playing":
                        self.game.update_effects(self.dt)
                        self._update_ai()
                        result = self.game.result()
                        if result is not None and not self.game.is_animating():
                            self._finish_game(result)
                elif self.state == "saved":
                    self._process_saved(events)
                elif self.state == "replay":
                    self._process_replay(events)
                else:
                    self._process_game_over(events)
                self._render(mouse_pos)
        finally:
            self._shutdown()


def main():
    args, mode, depth, side = sys.argv[1:], None, 3, PURPLE
    usage = "Usage: main.py [pvp|cpu] [depth] [purple|green]"
    if args:
        if args[0] not in ("pvp", "cpu"):
            print(usage, "\nRun without arguments to open the interactive menu.")
            return
        mode = args[0]
        if len(args) >= 2:
            try:
                depth = max(1, int(args[1]))
            except ValueError:
                print(usage)
                return
        if len(args) >= 3:
            choice = args[2].lower()
            if choice in ("purple", "red"):
                side = PURPLE
            elif choice in ("green", "black"):
                side = GREEN
            else:
                print(usage)
                return
    Application(mode, depth, side).run()


if __name__ == "__main__":
    main()
