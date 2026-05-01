from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

from .rules import markdown_export, report_text, truthy
from .storage import Store, now_iso

YES_NO = ("yes", "no")


def yn(value: str) -> bool:
    value = str(value).lower()
    if value in {"yes", "y", "true", "1"}:
        return True
    if value in {"no", "n", "false", "0"}:
        return False
    raise argparse.ArgumentTypeError("expected yes/no")


def add_bool_arg(parser: argparse.ArgumentParser, name: str, help_text: str) -> None:
    parser.add_argument(f"--{name.replace('_', '-')}", type=yn, default=False, help=help_text + " (yes/no)")


def base_entry(args: argparse.Namespace, type_: str) -> Dict[str, Any]:
    return {"type": type_, "timestamp": args.timestamp or now_iso(), "notes": getattr(args, "notes", None) or ""}


def cmd_check(args: argparse.Namespace) -> int:
    store = Store.open(args.data_file)
    entry = base_entry(args, "check")
    entry.update({
        "contact_state": args.contact_state,
        "load_type": args.load_type,
        "side": args.side,
        "duration_seconds": args.duration,
        "context": args.context,
        "confidence": args.confidence,
        "eating_related": args.eating_related,
    })
    store.add(entry)
    print(f"Logged jaw check: {entry['contact_state']} / {entry['load_type']} ({entry['confidence']}).")
    print("Observation only: keep notes for dentist discussion; this is not a diagnosis.")
    return 0


def cmd_morning(args: argparse.Namespace) -> int:
    store = Store.open(args.data_file)
    entry = base_entry(args, "morning")
    entry.update({
        "jaw_fatigue": args.jaw_fatigue,
        "headache": args.headache,
        "tooth_sensitivity": args.tooth_sensitivity,
        "partner_report": args.partner_report or "",
        "guard_used": args.guard_used,
        "guard_notes": args.guard_notes or "",
        "sleep_context": args.sleep_context or "",
    })
    store.add(entry)
    print("Logged morning sleep-bruxism clues (suspected clues only, not a diagnosis).")
    return 0


def cmd_symptom(args: argparse.Namespace) -> int:
    store = Store.open(args.data_file)
    entry = base_entry(args, "symptom")
    entry.update({
        "location": args.location,
        "severity": args.severity,
        "quality": args.quality,
        "trend": args.trend,
        "limited_opening": args.limited_opening,
        "clicking": args.clicking,
        "swelling": args.swelling,
        "trauma": args.trauma,
        "locked_jaw": args.locked_jaw,
        "fever_infection": args.fever_infection,
        "neurologic_symptoms": args.neurologic_symptoms,
        "trouble_breathing_swallowing": args.trouble_breathing_swallowing,
        "rapidly_worsening_severe_pain": args.rapidly_worsening_severe_pain or (args.trend == "rapidly_worsening" and args.severity >= 7),
    })
    store.add(entry)
    print(f"Logged symptom: {entry['location']} severity {entry['severity']}/10.")
    if any(truthy(entry.get(k)) for k in ["swelling", "trauma", "locked_jaw", "fever_infection", "neurologic_symptoms", "trouble_breathing_swallowing", "rapidly_worsening_severe_pain"]):
        print("URGENT: red flags reported. Seek urgent dental/medical care; do not self-manage with this diary.")
    return 0


def cmd_guard(args: argparse.Namespace) -> int:
    store = Store.open(args.data_file)
    entry = base_entry(args, "guard")
    entry.update({
        "appliance_type": args.appliance_type,
        "comfort": args.comfort,
        "pressure_side": args.pressure_side,
        "visible_marks": args.visible_marks or "",
        "cleaning_done": args.cleaning_done,
        "dentist_instruction_ref": args.dentist_instruction_ref or "",
    })
    store.add(entry)
    print("Logged guard/appliance observation. Do not adjust appliances yourself; discuss concerns with a dentist.")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    store = Store.open(args.data_file)
    print(report_text(store.recent_entries(args.days), args.days), end="")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    store = Store.open(args.data_file)
    entries = store.entries()
    if args.format == "json":
        print(json.dumps({"schema_version": store.data.get("schema_version", 1), "entries": entries}, indent=2, sort_keys=True))
    else:
        print(markdown_export(entries), end="")
    return 0


def cmd_sample(args: argparse.Namespace) -> int:
    store = Store.open(args.data_file)
    if args.clear:
        store.data["entries"] = []
        store.save()
    base = datetime.now(timezone.utc).replace(microsecond=0)
    samples: List[Dict[str, Any]] = [
        {"type": "check", "timestamp": (base - timedelta(days=3, hours=3)).isoformat(), "contact_state": "clenched", "load_type": "clenching", "side": "both", "duration_seconds": 5, "context": "desk_work", "confidence": "high", "eating_related": False, "notes": "noticed while coding"},
        {"type": "check", "timestamp": (base - timedelta(days=2, hours=2)).isoformat(), "contact_state": "touching", "load_type": "bracing", "side": "left", "duration_seconds": 5, "context": "driving", "confidence": "medium", "eating_related": False, "notes": "traffic"},
        {"type": "check", "timestamp": (base - timedelta(days=1, hours=4)).isoformat(), "contact_state": "clenched", "load_type": "clenching", "side": "both", "duration_seconds": 5, "context": "desk_work", "confidence": "high", "eating_related": False, "notes": "deadline"},
        {"type": "morning", "timestamp": (base - timedelta(days=1)).isoformat(), "jaw_fatigue": True, "headache": True, "tooth_sensitivity": False, "partner_report": "", "guard_used": True, "guard_notes": "light marks", "sleep_context": "late caffeine", "notes": ""},
        {"type": "symptom", "timestamp": (base - timedelta(hours=20)).isoformat(), "location": "temple", "severity": 4, "quality": "tension", "trend": "stable", "limited_opening": False, "clicking": False, "swelling": False, "trauma": False, "locked_jaw": False, "fever_infection": False, "neurologic_symptoms": False, "trouble_breathing_swallowing": False, "rapidly_worsening_severe_pain": False, "notes": "after desk work"},
        {"type": "guard", "timestamp": (base - timedelta(hours=12)).isoformat(), "appliance_type": "dentist_guard", "comfort": 3, "pressure_side": "left", "visible_marks": "new left-side marks", "cleaning_done": True, "dentist_instruction_ref": "follow current dentist plan", "notes": "ask at next appointment"},
    ]
    for sample in samples:
        store.add(sample)
    print(f"Added {len(samples)} sample entries to {store.path}.")
    print("Run: occlusa --data-file PATH report --days 14")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="occlusa", description="Local jaw-load/bruxism self-observation diary CLI (non-diagnostic).")
    parser.add_argument("--data-file", default=None, help="JSON data file path (default: ~/.occlusa.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="Log a five-second awake jaw contact/clenching/tension check")
    p.add_argument("--contact-state", choices=["apart", "touching", "clenched", "grinding_noticed"], required=True)
    p.add_argument("--load-type", choices=["none", "contact", "clenching", "grinding", "bracing"], default="none")
    p.add_argument("--side", choices=["none", "left", "right", "both", "unsure"], default="unsure")
    p.add_argument("--duration", type=int, default=5)
    p.add_argument("--context", default="unspecified")
    p.add_argument("--confidence", choices=["low", "medium", "high"], default="medium")
    p.add_argument("--eating-related", type=yn, default=False)
    p.add_argument("--timestamp")
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("morning", help="Log morning sleep-bruxism clues")
    for name in ["jaw_fatigue", "headache", "tooth_sensitivity", "guard_used"]:
        add_bool_arg(p, name, f"{name.replace('_', ' ')} present")
    p.add_argument("--partner-report", default="")
    p.add_argument("--guard-notes", default="")
    p.add_argument("--sleep-context", default="")
    p.add_argument("--timestamp")
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_morning)

    p = sub.add_parser("symptom", help="Log pain/tension symptoms and red-flag fields")
    p.add_argument("--location", required=True)
    p.add_argument("--severity", type=int, choices=range(0, 11), metavar="0-10", required=True)
    p.add_argument("--quality", default="unspecified")
    p.add_argument("--trend", choices=["improving", "stable", "worsening", "rapidly_worsening"], default="stable")
    for name in ["limited_opening", "clicking", "swelling", "trauma", "locked_jaw", "fever_infection", "neurologic_symptoms", "trouble_breathing_swallowing", "rapidly_worsening_severe_pain"]:
        add_bool_arg(p, name, name.replace("_", " "))
    p.add_argument("--timestamp")
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_symptom)

    p = sub.add_parser("guard", help="Log night guard/appliance observations")
    p.add_argument("--appliance-type", default="unknown")
    p.add_argument("--comfort", type=int, choices=range(0, 6), metavar="0-5", default=0)
    p.add_argument("--pressure-side", choices=["none", "left", "right", "both", "unsure"], default="none")
    p.add_argument("--visible-marks", default="")
    p.add_argument("--cleaning-done", type=yn, default=False)
    p.add_argument("--dentist-instruction-ref", default="")
    p.add_argument("--timestamp")
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_guard)

    p = sub.add_parser("report", help="Produce a dentist-ready text report")
    p.add_argument("--days", type=int, default=14)
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("export", help="Export diary data")
    p.add_argument("--format", choices=["json", "markdown"], required=True)
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("sample", help="Seed sample data for a quick demo")
    p.add_argument("--clear", action="store_true", help="Clear existing entries before adding sample data")
    p.set_defaults(func=cmd_sample)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
