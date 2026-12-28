"""Save, list, and load finished game records as portable JSON files."""

import json
from datetime import datetime
from pathlib import Path

SAVES_DIR = Path(__file__).resolve().parent.parent / "saved_games"
RECORD_VERSION = 1


def build_record(game, mode, depth, human_side, result):
    """Create a JSON-serialisable snapshot of a finished game."""
    return {
        "version": RECORD_VERSION,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "mode": mode,
        "depth": depth,
        "human_side": human_side,
        "result": {key: result.get(key) for key in
                   ("title", "subtitle", "detail", "reason", "side", "is_draw")},
        "moves": [{"side": entry["side"], "text": entry["text"],
                   "move": list(entry["move"]), "capture": bool(entry.get("capture")),
                   "check": bool(entry.get("check"))} for entry in game.history],
        "final_grid": [row[:] for row in game.board.grid],
    }


def save_game(record, directory=None):
    """Write a record to an ISO-timestamped JSON file and return its path."""
    folder = Path(directory) if directory is not None else SAVES_DIR
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    path = folder / f"game_{now.strftime('%Y%m%d_%H%M%S_%f')}.json"
    payload = dict(record)
    payload.setdefault("version", RECORD_VERSION)
    payload.setdefault("saved_at", now.isoformat(timespec="seconds"))
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_game(path):
    """Load and validate one saved record; raise ValueError when malformed."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != RECORD_VERSION:
        raise ValueError("not a supported Chinese Chess save file")
    if not isinstance(data.get("moves"), list) or not isinstance(data.get("result"), dict):
        raise ValueError("save file is missing moves or result")
    for entry in data["moves"]:
        if (not isinstance(entry, dict) or not isinstance(entry.get("move"), list)
                or len(entry["move"]) != 4
                or not all(isinstance(v, int) for v in entry["move"])):
            raise ValueError("save file contains an invalid move entry")
    return data


def list_games(directory=None):
    """Return valid saved records newest-first; malformed files are ignored."""
    folder = Path(directory) if directory is not None else SAVES_DIR
    if not folder.is_dir():
        return []
    records = []
    for path in folder.glob("game_*.json"):
        try:
            record = load_game(path)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        record["_path"] = str(path)
        records.append(record)
    records.sort(key=lambda r: (r.get("saved_at", ""), r.get("_path", "")), reverse=True)
    return records
