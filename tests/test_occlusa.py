import json
from pathlib import Path

import pytest

from occlusa.cli import main, build_parser
from occlusa.rules import (
    classify_awake,
    classify_sleep,
    collect_red_flags,
    guard_questions,
    markdown_export,
    pattern_summary,
    red_flags_for_entry,
    report_text,
    symptom_summary,
)
from occlusa.storage import Store


def check(context="desk", confidence="high"):
    return {"type": "check", "timestamp": "2026-05-01T00:00:00+00:00", "contact_state": "clenched", "load_type": "clenching", "context": context, "confidence": confidence, "eating_related": False}


def symptom(**kwargs):
    e = {"type": "symptom", "timestamp": "2026-05-01T00:00:00+00:00", "location": "jaw", "severity": 3, "trend": "stable"}
    e.update(kwargs)
    return e


def test_awake_high_confidence_by_count():
    result = classify_awake([check() for _ in range(5)])
    assert result["confidence"] == "high"
    assert "high-confidence" in result["classification"]


def test_awake_medium_for_two_events():
    result = classify_awake([check(), check(confidence="medium")])
    assert result["confidence"] == "medium"


def test_awake_low_for_no_load():
    result = classify_awake([])
    assert result["count"] == 0
    assert result["confidence"] == "low"


def test_awake_ignores_eating_related():
    e = check(); e["eating_related"] = True
    assert classify_awake([e])["count"] == 0


def test_context_counter_orders_top_contexts():
    result = classify_awake([check("desk"), check("desk"), check("driving")])
    assert result["top_contexts"][0] == ("desk", 2)


def test_sleep_partner_report_medium():
    result = classify_sleep([{"type": "morning", "partner_report": "heard grinding"}])
    assert result["confidence"] == "medium"
    assert "partner report" in result["evidence"]


def test_sleep_low_with_limited_clues():
    result = classify_sleep([{"type": "morning", "jaw_fatigue": True, "headache": True}])
    assert result["confidence"] == "low"
    assert result["score"] == 2


def test_sleep_no_pattern():
    assert "no clear" in classify_sleep([])["classification"]


def test_red_flag_swelling():
    assert "swelling" in red_flags_for_entry(symptom(swelling=True))[0]


def test_red_flag_trend_and_severity():
    flags = red_flags_for_entry(symptom(severity=8, trend="rapidly_worsening"))
    assert any("rapidly worsening" in f for f in flags)


def test_collect_red_flags_unique():
    flags = collect_red_flags([symptom(swelling=True), symptom(swelling=True, trauma=True)])
    assert len(flags) == 2


def test_symptom_summary_values():
    result = symptom_summary([symptom(location="temple", severity=4), symptom(location="temple", severity=6)])
    assert result["count"] == 2
    assert result["avg_severity"] == 5.0
    assert result["top_locations"][0] == ("temple", 2)


def test_guard_questions_for_low_comfort_and_pressure():
    qs = guard_questions([{"type": "guard", "comfort": 1, "pressure_side": "left"}])
    assert any("comfort" in q for q in qs)
    assert any("left" in q for q in qs)


def test_guard_questions_for_bite_do_not_self_adjust():
    qs = guard_questions([{"type": "guard", "notes": "bite feels changed", "pressure_side": "none"}])
    assert any("do not self-adjust" in q for q in qs)


def test_pattern_summary_mentions_awake_and_symptoms():
    lines = pattern_summary([check(), symptom(severity=5)])
    text = "\n".join(lines)
    assert "Awake observations" in text
    assert "Symptoms" in text


def test_report_includes_disclaimer_and_counts():
    text = report_text([check(), symptom()], 14)
    assert "not a diagnosis" in text
    assert "- check: 1" in text
    assert "- symptom: 1" in text


def test_report_red_flag_escalates():
    text = report_text([symptom(swelling=True)], 7)
    assert "RED-FLAG ESCALATION" in text
    assert "urgent dental/medical care" in text


def test_markdown_export_contains_entries():
    md = markdown_export([check()])
    assert md.startswith("# Occlusa Export")
    assert "### Check" in md


def test_store_add_and_reload(tmp_path):
    path = tmp_path / "data.json"
    store = Store.open(str(path))
    store.add(check())
    assert path.exists()
    assert len(Store.open(str(path)).entries()) == 1


def test_store_opens_empty_existing_file(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("")
    store = Store.open(str(path))
    assert store.entries() == []


def test_store_recent_entries_filters_old(tmp_path):
    path = tmp_path / "data.json"
    store = Store.open(str(path))
    store.add({"type": "check", "timestamp": "2000-01-01T00:00:00+00:00"})
    assert store.recent_entries(1) == []


def test_parser_has_required_subcommands():
    help_text = build_parser().format_help()
    assert "check" in help_text and "morning" in help_text and "report" in help_text


def test_cli_sample_creates_entries(tmp_path, capsys):
    path = tmp_path / "demo.json"
    assert main(["--data-file", str(path), "sample", "--clear"]) == 0
    out = capsys.readouterr().out
    assert "Added 6 sample entries" in out
    assert len(json.loads(path.read_text())["entries"]) == 6


def test_cli_report_after_sample(tmp_path, capsys):
    path = tmp_path / "demo.json"
    main(["--data-file", str(path), "sample", "--clear"])
    capsys.readouterr()
    assert main(["--data-file", str(path), "report", "--days", "14"]) == 0
    out = capsys.readouterr().out
    assert "dentist-ready" in out
    assert "Classification" in out


def test_cli_check_command(tmp_path, capsys):
    path = tmp_path / "data.json"
    code = main(["--data-file", str(path), "check", "--contact-state", "clenched", "--load-type", "clenching", "--context", "desk_work", "--confidence", "high"])
    assert code == 0
    assert "Logged jaw check" in capsys.readouterr().out


def test_cli_morning_command(tmp_path):
    path = tmp_path / "data.json"
    main(["--data-file", str(path), "morning", "--jaw-fatigue", "yes", "--headache", "no", "--tooth-sensitivity", "yes", "--guard-used", "yes"])
    entries = json.loads(path.read_text())["entries"]
    assert entries[0]["jaw_fatigue"] is True
    assert entries[0]["headache"] is False


def test_cli_symptom_red_flag_prints_urgent(tmp_path, capsys):
    path = tmp_path / "data.json"
    main(["--data-file", str(path), "symptom", "--location", "jaw", "--severity", "9", "--trend", "rapidly_worsening"])
    assert "URGENT" in capsys.readouterr().out


def test_cli_guard_command(tmp_path):
    path = tmp_path / "data.json"
    main(["--data-file", str(path), "guard", "--appliance-type", "dentist_guard", "--comfort", "2", "--pressure-side", "left", "--cleaning-done", "yes"])
    entry = json.loads(path.read_text())["entries"][0]
    assert entry["appliance_type"] == "dentist_guard"
    assert entry["cleaning_done"] is True


def test_cli_export_json(tmp_path, capsys):
    path = tmp_path / "data.json"
    main(["--data-file", str(path), "sample", "--clear"])
    capsys.readouterr()
    main(["--data-file", str(path), "export", "--format", "json"])
    exported = json.loads(capsys.readouterr().out)
    assert len(exported["entries"]) == 6


def test_cli_export_markdown(tmp_path, capsys):
    path = tmp_path / "data.json"
    main(["--data-file", str(path), "check", "--contact-state", "apart"])
    capsys.readouterr()
    main(["--data-file", str(path), "export", "--format", "markdown"])
    assert "# Occlusa Export" in capsys.readouterr().out
