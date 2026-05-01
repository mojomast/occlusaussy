from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List

RED_FLAG_FIELDS = {
    "swelling": "swelling",
    "trauma": "recent trauma or injury",
    "locked_jaw": "locked jaw or inability to open/close normally",
    "fever_infection": "fever or infection signs",
    "neurologic_symptoms": "neurologic symptoms such as numbness, weakness, or facial droop",
    "rapidly_worsening_severe_pain": "rapidly worsening severe pain",
    "trouble_breathing_swallowing": "trouble breathing or swallowing",
}

URGENT_MESSAGE = (
    "Urgent boundary: entries include red flags. Seek urgent dental/medical care, "
    "especially for swelling, trauma, locked jaw, fever/infection signs, neurologic "
    "symptoms, rapidly worsening severe pain, or trouble breathing/swallowing."
)

DISCLAIMER = (
    "Occlusa is a self-observation diary, not a diagnosis. It does not diagnose TMJ "
    "disorder, bruxism, dental disease, infection, bite problems, or guard fit."
)


def truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on", "present"}


def red_flags_for_entry(entry: Dict[str, Any]) -> List[str]:
    flags = [label for field, label in RED_FLAG_FIELDS.items() if truthy(entry.get(field))]
    if entry.get("trend") == "rapidly_worsening" and int(entry.get("severity") or 0) >= 7:
        if RED_FLAG_FIELDS["rapidly_worsening_severe_pain"] not in flags:
            flags.append(RED_FLAG_FIELDS["rapidly_worsening_severe_pain"])
    return flags


def collect_red_flags(entries: Iterable[Dict[str, Any]]) -> List[str]:
    found: List[str] = []
    for entry in entries:
        found.extend(red_flags_for_entry(entry))
    return sorted(set(found))


def classify_awake(entries: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    checks = [e for e in entries if e.get("type") == "check" and not truthy(e.get("eating_related"))]
    load_checks = [e for e in checks if e.get("contact_state") in {"touching", "clenched"} or e.get("load_type") in {"clenching", "grinding", "bracing"}]
    high_conf = [e for e in load_checks if e.get("confidence") == "high"]
    contexts = Counter(e.get("context") or "unspecified" for e in load_checks)
    count = len(load_checks)
    if count >= 5 or len(high_conf) >= 3:
        level = "high-confidence awake clenching/contact pattern"
        confidence = "high"
    elif count >= 2:
        level = "possible awake clenching/contact pattern"
        confidence = "medium"
    elif count == 1:
        level = "single awake load observation"
        confidence = "low"
    else:
        level = "no clear awake load pattern in this window"
        confidence = "low"
    return {"classification": level, "confidence": confidence, "count": count, "top_contexts": contexts.most_common(3)}


def classify_sleep(entries: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    mornings = [e for e in entries if e.get("type") == "morning"]
    clue_score = 0
    evidence = []
    for e in mornings:
        for key, label in [
            ("jaw_fatigue", "jaw fatigue"),
            ("headache", "morning headache"),
            ("tooth_sensitivity", "tooth sensitivity"),
            ("guard_used", "guard observation context"),
        ]:
            if truthy(e.get(key)):
                clue_score += 1
                evidence.append(label)
        if e.get("partner_report"):
            clue_score += 2
            evidence.append("partner report")
        if e.get("guard_notes"):
            clue_score += 1
            evidence.append("guard notes")
    if clue_score >= 6 or any(x == "partner report" for x in evidence):
        classification = "sleep bruxism clues present (suspected, not diagnosed)"
        confidence = "medium"
    elif clue_score >= 2:
        classification = "limited overnight clues (low-confidence suspicion)"
        confidence = "low"
    else:
        classification = "no clear overnight pattern in this window"
        confidence = "low"
    return {"classification": classification, "confidence": confidence, "score": clue_score, "evidence": sorted(set(evidence))}


def guard_questions(entries: Iterable[Dict[str, Any]]) -> List[str]:
    questions = []
    for e in entries:
        if e.get("type") != "guard":
            continue
        comfort = int(e.get("comfort") or 0)
        if comfort and comfort <= 2:
            questions.append("Guard comfort was low; ask dentist whether fit should be reviewed.")
        if e.get("pressure_side") and e.get("pressure_side") != "none":
            questions.append(f"New or notable guard pressure on {e.get('pressure_side')}; ask dentist.")
        notes = " ".join(str(e.get(k) or "") for k in ("visible_marks", "notes")).lower()
        for word, q in [
            ("sore", "Mouth sore noted with appliance; ask dentist."),
            ("break", "Possible appliance breakage noted; ask dentist before continued assumptions."),
            ("crack", "Possible appliance crack noted; ask dentist."),
            ("bite", "Bite-feel change noted; ask dentist and do not self-adjust."),
            ("pain", "Pain with appliance noted; ask dentist."),
        ]:
            if word in notes:
                questions.append(q)
    return sorted(set(questions))


def symptom_summary(entries: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    symptoms = [e for e in entries if e.get("type") == "symptom"]
    locations = Counter(e.get("location") or "unspecified" for e in symptoms)
    severities = [int(e.get("severity") or 0) for e in symptoms]
    trends = Counter(e.get("trend") or "unspecified" for e in symptoms)
    return {
        "count": len(symptoms),
        "max_severity": max(severities) if severities else 0,
        "avg_severity": round(sum(severities) / len(severities), 1) if severities else 0,
        "top_locations": locations.most_common(3),
        "trends": trends.most_common(),
    }


def pattern_summary(entries: Iterable[Dict[str, Any]]) -> List[str]:
    entries = list(entries)
    awake = classify_awake(entries)
    sleep = classify_sleep(entries)
    symptoms = symptom_summary(entries)
    lines = [
        f"Awake observations: {awake['classification']} ({awake['count']} non-eating load checks, confidence {awake['confidence']}).",
        f"Overnight clues: {sleep['classification']} (score {sleep['score']}, confidence {sleep['confidence']}).",
        f"Symptoms: {symptoms['count']} entries, max severity {symptoms['max_severity']}/10, average {symptoms['avg_severity']}/10.",
    ]
    if awake["top_contexts"]:
        lines.append("Top awake contexts: " + ", ".join(f"{k} ({v})" for k, v in awake["top_contexts"]))
    if symptoms["top_locations"]:
        lines.append("Common symptom locations: " + ", ".join(f"{k} ({v})" for k, v in symptoms["top_locations"]))
    if sleep["evidence"]:
        lines.append("Sleep clue evidence: " + ", ".join(sleep["evidence"]))
    return lines


def report_text(entries: List[Dict[str, Any]], days: int) -> str:
    red_flags = collect_red_flags(entries)
    awake = classify_awake(entries)
    sleep = classify_sleep(entries)
    symptoms = symptom_summary(entries)
    questions = guard_questions(entries)
    counts = Counter(e.get("type") for e in entries)

    lines = [
        f"Occlusa dentist-ready self-observation report ({days} days)",
        "=" * 58,
        DISCLAIMER,
        "",
        "Classification (non-diagnostic):",
        f"- Awake load: {awake['classification']} | confidence: {awake['confidence']}",
        f"- Overnight clues: {sleep['classification']} | confidence: {sleep['confidence']}",
        f"- Symptom load: {symptoms['count']} entries, max severity {symptoms['max_severity']}/10",
        "",
        "Event counts:",
    ]
    for key in ["check", "morning", "symptom", "guard"]:
        lines.append(f"- {key}: {counts.get(key, 0)}")
    lines.extend(["", "Pattern summary:"])
    lines.extend(f"- {line}" for line in pattern_summary(entries))
    if red_flags:
        lines.extend(["", "RED-FLAG ESCALATION:", f"- {URGENT_MESSAGE}"])
        lines.extend(f"- Reported flag: {flag}" for flag in red_flags)
    else:
        lines.extend(["", "Red flags:", "- No urgent red-flag fields were reported in this window."])
    lines.extend(["", "Dentist discussion prompts:"])
    if questions:
        lines.extend(f"- {q}" for q in questions)
    else:
        lines.append("- Bring this diary to a dentist if symptoms persist, worsen, or concern you.")
    lines.extend([
        "- Ask whether observed patterns warrant professional evaluation or instructions.",
        "- Do not adjust, trim, or stop a prescribed appliance based on this app.",
        "- Use this as observation only; follow clinician guidance.",
    ])
    return "\n".join(lines) + "\n"


def markdown_export(entries: List[Dict[str, Any]]) -> str:
    lines = ["# Occlusa Export", "", DISCLAIMER, "", "## Entries", ""]
    for e in entries:
        lines.append(f"### {e.get('type', 'entry').title()} — {e.get('timestamp', '')}")
        for k, v in sorted(e.items()):
            if k in {"type", "timestamp"}:
                continue
            lines.append(f"- **{k}**: {v}")
        lines.append("")
    return "\n".join(lines)
