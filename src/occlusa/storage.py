from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA_VERSION = 1
ENTRY_TYPES = ("check", "morning", "symptom", "guard")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_time(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def default_data_file() -> Path:
    return Path.home() / ".occlusa.json"


@dataclass
class Store:
    path: Path
    data: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def open(cls, path: Optional[str] = None) -> "Store":
        p = Path(path).expanduser() if path else default_data_file()
        if p.exists() and p.stat().st_size > 0:
            with p.open("r", encoding="utf-8") as f:
                loaded = json.load(f)
        else:
            loaded = {"schema_version": SCHEMA_VERSION, "entries": []}
        loaded.setdefault("schema_version", SCHEMA_VERSION)
        loaded.setdefault("entries", [])
        return cls(p, loaded)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, sort_keys=True)
            f.write("\n")
        tmp.replace(self.path)

    def add(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        entry = dict(entry)
        entry.setdefault("timestamp", now_iso())
        entry.setdefault("id", f"{entry['type']}-{len(self.data['entries']) + 1}")
        self.data["entries"].append(entry)
        self.save()
        return entry

    def entries(self) -> List[Dict[str, Any]]:
        return list(self.data.get("entries", []))

    def recent_entries(self, days: int, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
        from datetime import timedelta

        end = now or datetime.now(timezone.utc)
        start = end - timedelta(days=days)
        out = []
        for entry in self.entries():
            try:
                ts = parse_time(entry.get("timestamp") or entry.get("date"))
            except Exception:
                continue
            if start <= ts <= end:
                out.append(entry)
        return out
