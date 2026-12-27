#!/usr/bin/env python3
"""Aggregate a queue run directory (smoke or Step B) into episodes.csv, tables.json and failure_patterns.json. Plain python3.

  python3 -B aggregate.py <run dir> <out dir>

Reads <run dir>/<cell>/result.json (and episode_timeout.json for killed episodes, scored as not passed in every column) and queue_log.jsonl.
Pass columns: raw = RoboEval checker on the raw trace; rule = RoboEval checker with the reporting rule; rule+supp = `scored_pass_with_rule`
(rule verdict, supplementary check not False, final position consistent, no harness error). Failure patterns are heuristic labels computed from
result fields (labelled as inferred in the report); every episode gets exactly one primary label from the first matching rule below.
"""
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

run_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
out_dir.mkdir(parents=True, exist_ok=True)
plan = json.loads((run_dir / 'plan.json').read_text())
queue_log = [json.loads(l) for l in (run_dir / 'queue_log.jsonl').read_text().splitlines() if l.strip()]
episode_log = {}
for line in queue_log:
    if line.get('event') == 'episode':
        episode_log[line['cell']] = line         # last attempt wins


def failure_label(result):
    """First matching rule; labels are heuristics from result fields, not a causal diagnosis."""
    if result['outcome'] == 'episode_timeout':
        return 'episode_wall_limit_900s'
    if result['outcome'] == 'not_run':
        return 'not_run'
    if result.get('error'):
        return 'harness_or_model_error'
    if result['scored_pass_with_rule']:
        return 'pass'
    if result['roboeval_rule'] and result['supplementary_rule'] is False:
        return 'roboeval_accepts_supplementary_rejects'
    if result['roboeval_rule']:
        return 'passed_checker_but_final_position_inconsistent'
    if result['call_budget_exhausted']:
        return 'call_budget_exhausted'
    if result['failed_task_calls'] and result['failed_task_calls'] >= 3:
        return 'repeated_failed_tool_calls'
    if result['report_location'] and not result['reporting_rule_applied'] and result['ending'] != 'no_answer':
        return 'ended_away_from_report_location'
    if result['report_location'] is None and result['expects_timeout'] is False and result['task_tool_calls'] == 0:
        return 'no_task_tool_called'
    if result['task_tool_calls'] == 0:
        return 'no_task_tool_called'
    return 'checker_rejects_trace_or_report'


rows = []
for cell in plan['cells']:
    directory = run_dir / cell['id']
    base = dict(cell=cell['id'], system=cell['system'], model=cell['model'], family=cell['family'], state=cell['state'], paraphrase=cell['paraphrase'],
                seed=cell['seed'], expects_timeout=cell['expects_timeout'])
    log = episode_log.get(cell['id'], {})
    if (directory / 'result.json').exists():
        r = json.loads((directory / 'result.json').read_text())
        base.update(outcome='finished', ending=r['ending'], error=r['error'], answer_chars=len(r['answer'] or ''), reporting_rule_applied=r['reporting_rule_applied'],
                    report_location=r['report_location'], roboeval_raw=r['roboeval_checker_passed'], roboeval_rule=r['roboeval_checker_passed_with_rule'],
                    supplementary_applicable=r['supplementary_applicable'], supplementary_raw=r['supplementary_passed'], supplementary_rule=r['supplementary_passed_with_rule'],
                    scored_pass_raw=r['scored_pass'], scored_pass_with_rule=r['scored_pass_with_rule'], final_position_consistent=r['final_position_consistent'],
                    model_requests=r['model_requests'], model_errors=r['model_errors'], input_tokens=r['input_tokens'], output_tokens=r['output_tokens'],
                    wall_seconds=r['seconds'], setup_seconds=r['setup_seconds'], task_tool_calls=r['task_tool_calls'], failed_task_calls=r['failed_task_calls'],
                    tool_errors_returned=r['tool_errors_returned'], tool_calls_all=r['tool_calls_all'], native_ops=r['native_ops'], go_to_arrivals=r['go_to_arrivals'],
                    call_budget_exhausted=r['call_budget_exhausted'], nav_status_counts=json.dumps(r.get('nav_status_counts', {})),
                    ollama_eval_s=round(r['ollama_totals_ns_or_counts']['eval_duration'] / 1e9, 1), ollama_total_s=round(r['ollama_totals_ns_or_counts']['total_duration'] / 1e9, 1),
                    ollama_fields_present=r['ollama_fields_present_in_requests'], gpu=json.dumps(log.get('gpu')))
    elif (directory / 'episode_timeout.json').exists():
        base.update(outcome='episode_timeout', ending='killed_at_900s', error=None, roboeval_raw=False, roboeval_rule=False, scored_pass_raw=False, scored_pass_with_rule=False,
                    supplementary_rule=None, supplementary_raw=None, wall_seconds=900.0, gpu=json.dumps(log.get('gpu')), model_requests=None, input_tokens=None, output_tokens=None,
                    failed_task_calls=None, tool_errors_returned=None, task_tool_calls=None, call_budget_exhausted=None, report_location=None, reporting_rule_applied=None)
    else:
        base.update(outcome='not_run', roboeval_raw=None, roboeval_rule=None, scored_pass_raw=None, scored_pass_with_rule=None)
    base['failure_label'] = failure_label(base) if base['outcome'] != 'not_run' else 'not_run'
    rows.append(base)

fields = sorted({k for r in rows for k in r}, key=lambda k: (k not in ('cell', 'system', 'model', 'family', 'state', 'paraphrase', 'seed'), k))
with (out_dir / 'episodes.csv').open('w', newline='') as handle:
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

def mean(values):
    values = [v for v in values if v is not None]
    return round(statistics.mean(values), 1) if values else None

tables = {}
for key_name, key_fn in (('system_x_model', lambda r: f"{r['system']} | {r['model']}"), ('system', lambda r: r['system']), ('model', lambda r: r['model'])):
    groups = defaultdict(list)
    for r in rows:
        if r['outcome'] != 'not_run':
            groups[key_fn(r)].append(r)
    table = {}
    for name, group in sorted(groups.items()):
        n = len(group)
        table[name] = dict(
            n=n, pass_raw=sum(bool(r['roboeval_raw']) for r in group), pass_with_rule=sum(bool(r['roboeval_rule']) for r in group),
            pass_with_rule_and_supplementary=sum(bool(r['scored_pass_with_rule']) for r in group),
            episode_timeouts=sum(r['outcome'] == 'episode_timeout' for r in group),
            model_requests_mean=mean(r['model_requests'] for r in group), input_tokens_mean=mean(r['input_tokens'] for r in group),
            generated_tokens_mean=mean(r['output_tokens'] for r in group), wall_seconds_mean=mean(r['wall_seconds'] for r in group),
            wall_seconds_total=round(sum(r['wall_seconds'] or 0 for r in group)),
            tool_errors_total=sum((r['failed_task_calls'] or 0) + (r['tool_errors_returned'] or 0) for r in group),
            failed_task_calls_total=sum(r['failed_task_calls'] or 0 for r in group), tool_errors_returned_total=sum(r['tool_errors_returned'] or 0 for r in group),
            model_requests_total=sum(r['model_requests'] or 0 for r in group), generated_tokens_total=sum(r['output_tokens'] or 0 for r in group))
    tables[key_name] = table
(out_dir / 'tables.json').write_text(json.dumps(tables, indent=1))

labels = Counter(r['failure_label'] for r in rows if r['failure_label'] not in ('pass', 'not_run'))
examples = {}
for r in rows:
    if r['failure_label'] not in ('pass', 'not_run') and r['failure_label'] not in examples:
        examples[r['failure_label']] = r['cell']
(out_dir / 'failure_patterns.json').write_text(json.dumps(dict(counts=labels.most_common(), first_example_cell=examples, episodes=len(rows), not_run=sum(r['outcome'] == 'not_run' for r in rows)), indent=1))
print('episodes', len(rows), 'not_run', sum(r['outcome'] == 'not_run' for r in rows))
for name, t in tables['system_x_model'].items():
    print(name, {k: t[k] for k in ('n', 'pass_raw', 'pass_with_rule', 'pass_with_rule_and_supplementary', 'episode_timeouts', 'wall_seconds_mean')})
print(labels.most_common())
