import json
import math
import runpy
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def environment(init, plugin):
    if init.get('type') != 'system':
        return None
    plugins = init.get('plugins')
    if not isinstance(plugins, list) or init.get('mcp_servers') != []:
        return None
    if not all(isinstance(p, dict) and isinstance(p.get('name'), str) for p in plugins):
        return None
    loaded = [p.get('path') for p in plugins if p['name'] == 'kagestack']
    expected = [plugin.resolve()] if plugin else []
    if not all(isinstance(path, str) and path for path in loaded):
        return None
    if [Path(path).resolve() for path in loaded] != expected:
        return None
    model = init.get('model')
    if not isinstance(model, str) or not model:
        return None
    return model, tuple(sorted(p['name'] for p in plugins if p['name'] != 'kagestack'))


def inspect_run(run, plugin, code):
    try:
        events = [
            json.loads(line)
            for line in run.transcript.read_text().splitlines()
            if line.strip()
        ]
    except (OSError, ValueError):
        return None, None
    if not all(isinstance(e, dict) for e in events):
        return None, None
    starts = [e for e in events if e.get('subtype') == 'init']
    results = [e for e in events if e.get('type') == 'result']
    if len(starts) != 1 or len(results) != 1 or code:
        return None, None
    result = results[0]
    if result.get('is_error') is not False or result.get('subtype') != 'success':
        return None, None
    cost = result.get('total_cost_usd')
    if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
        cost = None
    return environment(starts[0], plugin), cost


def aggregate(rows, required):
    valid = [facts for facts, _ in rows if facts]
    wins = sum(all(facts[key] for key in required) for facts in valid)
    costs = [cost for facts, cost in rows if facts and cost is not None]
    total = math.fsum(costs) if len(costs) == len(rows) else None
    checks = Counter()
    for facts in valid:
        checks.update(facts)
    return {
        'attempts': len(rows),
        'invalid': len(rows) - len(valid),
        'verified': wins,
        'passed_checks': checks,
        'cost_usd': total,
        'cost_per_verified_usd': total / wins if wins and total is not None else None,
    }


def compare(eval_dir, spec, workdir, arms, jobs, codes):
    score = runpy.run_path(str(eval_dir / 'score.py'))['score']
    groups = {label: [] for label, _, _ in arms}
    profiles = set()
    required = spec['outcome']
    for (run, plugin), code in zip(jobs, codes, strict=True):
        profile, cost = inspect_run(run, plugin, code)
        facts = {}
        if profile:
            profiles.add(profile)
            facts = {
                key: value
                for key, value in score(run).items()
                if isinstance(value, bool)
            }
            if not facts.keys() >= set(required):
                facts = {}
        groups[run.variant].append((facts, cost))
    totals = {
        label: dict(aggregate(groups[label], required), commit=sha)
        for label, _, sha in arms
    }
    data = {
        'task': eval_dir.name,
        'generated': datetime.now(timezone.utc).isoformat(),
        'model': next(iter(profiles))[0] if len(profiles) == 1 else None,
        'comparable': len(profiles) == 1
        and not any(row['invalid'] for row in totals.values()),
        'outcome': required,
        'arms': totals,
    }
    encoded = json.dumps(data, indent=2)
    (workdir / 'benchmark.json').write_text(encoded)
    print(encoded)
    return 0 if data['comparable'] else 2
