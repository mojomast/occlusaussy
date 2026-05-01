# Occlusa

Occlusa is a local-first Python CLI for safe jaw-load, occlusion, suspected bruxism, and night-guard self-observation. It helps people keep a dentist-ready diary of awake teeth contact/clenching, morning sleep-bruxism clues, symptoms, red flags, and appliance observations.

Occlusa **does not diagnose** TMJ disorder, bruxism, dental disease, infection, bite problems, or appliance fit. It records observations and creates discussion prompts for dental/medical professionals.

## Install

From this project directory:

```bash
python3 -m pip install -e .
```

For development/testing, install pytest if needed:

```bash
python3 -m pip install pytest
```

You can also run without installing by setting `PYTHONPATH=src`:

```bash
PYTHONPATH=src python3 -m occlusa --help
```

## Data storage

By default, Occlusa stores JSON data at:

```text
~/.occlusa.json
```

Use `--data-file PATH` on any command to choose a local file.

## Usage examples

Seed demo data:

```bash
occlusa --data-file demo.json sample
```

Log a five-second awake jaw check:

```bash
occlusa --data-file demo.json check --contact-state clenched --load-type clenching --side both --context desk_work --confidence high --duration 5 --notes "noticed during coding"
```

Log morning sleep-bruxism clues:

```bash
occlusa --data-file demo.json morning --jaw-fatigue yes --headache yes --tooth-sensitivity no --partner-report "heard grinding" --guard-used yes --guard-notes "visible marks" --sleep-context "late caffeine"
```

Log symptoms and red flags:

```bash
occlusa --data-file demo.json symptom --location temple --severity 4 --quality tension --trend stable --limited-opening no --clicking no
occlusa --data-file demo.json symptom --location jaw --severity 9 --trend rapidly_worsening --swelling yes
```

Log guard/appliance observations:

```bash
occlusa --data-file demo.json guard --appliance-type dentist_guard --comfort 3 --pressure-side left --visible-marks "new left wear" --cleaning-done yes --notes "ask dentist about pressure"
```

Create a dentist-ready report:

```bash
occlusa --data-file demo.json report --days 14
```

Export data:

```bash
occlusa --data-file demo.json export --format json
occlusa --data-file demo.json export --format markdown
```

## Safety boundaries

Occlusa provides self-observation and dentist-discussion prompts only. It never recommends appliance adjustment, bite changes, stopping prescribed care, or treatment. If entries include swelling, trauma, locked jaw, fever/infection signs, neurologic symptoms, rapidly worsening severe pain, or trouble breathing/swallowing, reports escalate to urgent dental/medical care.

## Run tests

```bash
python3 -m pytest tests/ -q
```
