"""kernelmind command line.

  kernelmind list
  kernelmind validate [TASK ...] [--backend docker|local]
  kernelmind run --agent mini --model claude-opus-5-5 --max-cost 20 [--tasks ...] [--attempts 3]
  kernelmind report results/<run-id> [...]
  kernelmind export --tasks-dir envs --out dist/harbor [TASK ...]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .task import TASKS_DIR, TIERS, load_tasks


def cmd_list(args) -> int:
    for t in load_tasks(tier=args.tier):
        print(f"{t.id:40} tier {t.tier} ({TIERS[t.tier]:11}) {t.meta['root_cause']:28} {t.meta['origin']}")
    return 0


def cmd_validate(args) -> int:
    from .validate import validate_task
    all_ok = True
    report = []
    root = Path(args.tasks_dir).expanduser().resolve() if args.tasks_dir else TASKS_DIR
    for task in load_tasks(args.tasks or None, args.tier, root):
        checks = validate_task(task, args.backend)
        ok = all(c.ok for c in checks)
        all_ok &= ok
        print(f"\n{'OK  ' if ok else 'FAIL'} {task.id}")
        for c in checks:
            v = c.verdict
            score = f"{v.checks_passed}/{v.checks_total}" if v and v.checks_total is not None else ""
            got = "-" if v is None else ("pass" if v.passed else "fail")
            print(f"   {'ok ' if c.ok else 'BAD'} {c.kind:11} {c.subject:24} expect {c.expected:4} got {got:4} "
                  f"{score:>9}  {c.reason}")
            report.append({"task": c.task, "subject": c.subject, "kind": c.kind, "expected": c.expected,
                           "ok": c.ok, "reason": c.reason,
                           "verdict": v.to_dict() if v else None, "seconds": round(c.seconds, 1)})
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2))
    print("\nALL TASKS VALID" if all_ok else "\nVALIDATION FAILED")
    return 0 if all_ok else 1


def cmd_run(args) -> int:
    from .run import run
    root = Path(args.tasks_dir).expanduser().resolve() if args.tasks_dir else TASKS_DIR
    tasks = load_tasks(args.tasks or None, args.tier, root)
    if args.agent == "mini" and args.max_cost <= 0:
        raise SystemExit("--max-cost is required for model runs (total USD cap for this run)")
    run_dir = run(tasks, args.agent, args.model, args.attempts, args.backend, args.jobs, args.run_id,
                  args.max_cost, args.cost_per_attempt)
    from .report import load, markdown, summarize
    records = load([run_dir])
    print("\n" + markdown(summarize(records)))
    print(f"\nresults: {run_dir}")
    if args.agent == "oracle" and not all(r.get("passed") for r in records):
        print("ORACLE BELOW 100%: the harness or a task is broken")
        return 1
    return 0


def cmd_audit(args) -> int:
    from .audit import audit_task, summary_rows
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    root = Path(args.tasks_dir).expanduser().resolve()
    spent, results = 0.0, []
    for task in load_tasks(args.tasks or None, None, root):
        done = out / f"{task.id}.json"
        if done.exists() and (prev := json.loads(done.read_text()))["baseline_ok"]:  # resume: keep finished tasks
            results.append(prev)
            continue
        if args.model and spent >= args.max_cost:
            print(f"stopping: generation spend ${spent:.2f} reached --max-cost; rerun with the same --out to resume")
            break
        print(f"auditing {task.id} ...", flush=True)
        r, cost = audit_task(task, out, args.backend, args.model, args.mutants, args.near_misses, args.alternatives,
                             args.near_miss_mode, out / "requirements")
        spent += cost
        results.append(r)
        sus = (["starter"] if r.get("starter_passes") else []) + \
            [c["candidate"] for c in r["candidates"] if c["outcome"].endswith("suspect")]
        print(f"  baseline {'ok' if r['baseline_ok'] else 'BROKEN'}; suspects: {', '.join(sus) or 'none'}; ${cost:.3f}")
    table = "\n".join(summary_rows(results))
    (out / "summary.md").write_text(table + "\n")
    print("\n" + table + f"\n\ngeneration cost this run: ${spent:.2f}; details in {out}/<task>.json")
    return 0


def cmd_report(args) -> int:
    from .report import load, markdown, summarize
    rows = summarize(load([Path(d) for d in args.runs]), k=args.k)
    print(markdown(rows, k=args.k))
    return 0


def cmd_stress(args) -> int:
    from .stress import compare_known, report, run
    from .stress_probes import KNOWN, PROBES

    names = args.probes or list(PROBES)
    unknown = [n for n in names if n not in PROBES]
    if unknown:
        print(f"unknown probes: {unknown}; available: {list(PROBES)}", file=sys.stderr)
        return 2
    results = run([PROBES[n]() for n in names])
    print(report(results, Path(args.out) if args.out else None))
    print(json.dumps(compare_known(results, {k: v for k, v in KNOWN.items() if k in names}), indent=1))
    return 0


def cmd_stress_map(args) -> int:
    from .stress_map import markdown, scan

    md = markdown(scan(Path(args.src)), set(args.covered))
    if args.out:
        Path(args.out).write_text(md)
    print(md)
    return 0


def cmd_rescore(args) -> int:
    from .rescore import markdown, rows_from_log, summarize

    rows = [r for f in args.logs for r in rows_from_log(Path(f), args.reader, args.scorer)]
    md = markdown(summarize(rows))
    if args.out:
        Path(args.out).write_text(md)
    print(md)
    return 0


def _quiet_graders(verbose: bool) -> None:
    """The audit feeds graders malformed replies on purpose; their own parse-failure warnings
    (one per case, often with retries) would bury the report. --verbose shows them."""
    if not verbose:
        import logging
        import warnings

        logging.disable(logging.WARNING)
        warnings.filterwarnings("ignore")


def cmd_grader_audit(args) -> int:
    import asyncio

    _quiet_graders(args.verbose)

    from .graders.adapters import load_grader
    from .graders.core import Sample, audit, recall, report
    from .graders.known import KNOWN_INSPECT, KNOWN_LMEVAL, inspect_targets, lmeval_targets

    targets = []
    if args.recall:
        targets += inspect_targets(args.logs) if args.recall in ("inspect", "all") else []
        targets += lmeval_targets() if args.recall in ("lmeval", "all") else []
    if args.log:
        from .graders.inspect_adapter import grader_from_log
        for f in args.log:
            g, samples = grader_from_log(f, args.samples)
            targets += [(g, s) for s in samples]
    for spec in args.grader:
        meta = json.loads(args.metadata) if args.metadata else {}
        choices = args.choices.split("|") if args.choices else None
        targets.append((load_grader(spec), Sample(args.target, choices=choices, metadata=meta, output=args.output,
                                                  frames=args.frame)))
    if not targets:
        print("nothing to audit: give --grader, --log or --recall", file=sys.stderr)
        return 2

    async def go():
        out = []
        for g, s in targets:
            out += await audit(g, s)
        return out

    results = asyncio.run(go())
    print(report(results, Path(args.out) if args.out else None))
    if args.recall:
        known = {**(KNOWN_INSPECT if args.recall in ("inspect", "all") else {}),
                 **(KNOWN_LMEVAL if args.recall in ("lmeval", "all") else {})}
        print(json.dumps(recall(results, known), indent=1))
    return 0


def cmd_grader_diff(args) -> int:
    import asyncio

    _quiet_graders(args.verbose)

    from .graders.adapters import load_grader
    from .graders.diff import diff, load_rows, report

    a, b = load_grader(args.a), load_grader(args.b)
    rows = load_rows(args.data, args.limit)
    result = asyncio.run(diff(a, b, rows, args.output_field, args.target_field, args.choices_field, args.examples,
                       args.group_field))
    print(report(result, a.name, b.name, Path(args.out) if args.out else None))
    return 0


def cmd_bench(args) -> int:
    import asyncio

    _quiet_graders(args.verbose)

    from .graders import bench

    entries = bench.load_registry(Path(args.registry))
    if args.only:
        entries = [e for e in entries if any(o in e.id for o in args.only)]
    rows = asyncio.run(bench.run(entries, Path(args.cache)))
    print(bench.write(rows, Path(args.out)))
    return 0


def cmd_grader_sweep(args) -> int:
    import asyncio
    from dataclasses import asdict

    from .graders import sweep

    _quiet_graders(args.verbose)
    if args.framework == "lmeval":
        results, members = asyncio.run(sweep.sweep_lmeval(args.limit))
    else:
        tasks = sweep.inspect_tasks()[: args.limit] if args.limit else sweep.inspect_tasks()
        results, members = sweep.sweep_inspect(tasks, args.timeout), None
    md = sweep.ranking(results, members)
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(json.dumps([asdict(r) for r in results], indent=1))
        (out / "ranking.md").write_text(md)
    print(md)
    return 0


def cmd_export(args) -> int:
    from .export import to_harbor
    root = Path(args.tasks_dir).expanduser().resolve() if args.tasks_dir else TASKS_DIR
    for task in load_tasks(args.tasks or None, root=root):
        print(to_harbor(task, Path(args.out)))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="kernelmind")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("list", help="list tasks")
    s.add_argument("--tier", type=int)
    s.set_defaults(fn=cmd_list)

    s = sub.add_parser("validate", help="check starter fails, fixes pass, wrong fixes fail")
    s.add_argument("tasks", nargs="*")
    s.add_argument("--tier", type=int)
    s.add_argument("--backend", choices=["docker", "local"], default="docker")
    s.add_argument("--json", help="write a JSON report here")
    s.add_argument("--tasks-dir", help="validate tasks from another directory, e.g. a Terminal-Bench 2.0 checkout")
    s.set_defaults(fn=cmd_validate)

    s = sub.add_parser("export", help="write tasks in Harbor (Terminal-Bench 2.0) format")
    s.add_argument("tasks", nargs="*")
    s.add_argument("--tasks-dir", help="default: tasks/")
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_export)

    s = sub.add_parser("run", help="run an agent on tasks")
    s.add_argument("--agent", default="mini", choices=["mini", "oracle"])
    s.add_argument("--model", help="LiteLLM model name: claude-opus-5-5, gpt-6.1-sol, ollama_chat/qwen3:8b")
    s.add_argument("--tasks", nargs="*")
    s.add_argument("--tier", type=int)
    s.add_argument("--tasks-dir", help="default: tasks/ (e.g. envs)")
    s.add_argument("--attempts", type=int, default=1)
    s.add_argument("--jobs", type=int, default=4)
    s.add_argument("--backend", choices=["docker", "local"], default="docker")
    s.add_argument("--run-id", help="reuse an id to resume an interrupted run")
    s.add_argument("--max-cost", type=float, default=0.0, help="hard total USD cap for this run (required for models)")
    s.add_argument("--cost-per-attempt", type=float, default=2.0, help="USD cap per attempt (default 2)")
    s.set_defaults(fn=cmd_run)

    s = sub.add_parser("audit", help="probe another benchmark's verifiers with near-miss and alternative solutions")
    s.add_argument("tasks", nargs="*")
    s.add_argument("--tasks-dir", required=True, help="e.g. external/tb2")
    s.add_argument("--out", required=True, help="results directory; rerun with the same one to resume")
    s.add_argument("--model", help="LiteLLM model for near misses and alternatives (omit for mutants only)")
    s.add_argument("--max-cost", type=float, default=1.0, help="USD cap on generation for this run")
    s.add_argument("--mutants", type=int, default=6)
    s.add_argument("--near-misses", type=int, default=4)
    s.add_argument("--alternatives", type=int, default=2)
    s.add_argument("--near-miss-mode", choices=["category", "requirement", "repeat"], default="category",
                   help="category: --near-misses in distinct categories; requirement: one per instruction requirement")
    s.add_argument("--backend", choices=["docker", "local"], default="docker")
    s.set_defaults(fn=cmd_audit)

    s = sub.add_parser("report", help="leaderboard from one or more run directories")
    s.add_argument("runs", nargs="+")
    s.add_argument("-k", type=int, default=2)
    s.set_defaults(fn=cmd_report)

    s = sub.add_parser("stress", help="stress-test Inspect scorers with meaning-preserving rewrites (needs inspect_ai/inspect_evals)")
    s.add_argument("probes", nargs="*", help="probe names; default all")
    s.add_argument("--out", help="write results.json and summary.md here")
    s.set_defaults(fn=cmd_stress)

    s = sub.add_parser("stress-map", help="map inspect_evals evals to their scorers: exposure to built-in findings, audit queue")
    s.add_argument("src", help="inspect_evals checkout's src/inspect_evals directory")
    s.add_argument("--covered", nargs="*", default=["sosbench", "coconot", "writingbench", "simpleqa", "strong_reject", "vqa_rad", "macbench"],
                   help="evals that already have a probe (left out of the audit queue)")
    s.add_argument("--out", help="write the markdown here")
    s.set_defaults(fn=cmd_stress_map)

    s = sub.add_parser("rescore", help="re-read answers in finished Inspect logs; count verdicts a robust parser changes")
    s.add_argument("logs", nargs="+", help=".eval log files")
    s.add_argument("--reader", choices=["choice", "grader_word"], default="choice")
    s.add_argument("--scorer", help="score name in the log (default: the first)")
    s.add_argument("--out", help="write the markdown table here")
    s.set_defaults(fn=cmd_rescore)

    s = sub.add_parser("grader-audit", help="audit any grader (python:, cmd:, inspect:, lmeval:) with meaning-preserving rewrites")
    s.add_argument("--grader", action="append", default=[], help="grader spec; repeatable")
    s.add_argument("--target", default="", help="the correct answer for --grader")
    s.add_argument("--choices", help="options, separated by |")
    s.add_argument("--metadata", help="sample metadata as JSON (some scorers read it)")
    s.add_argument("--output", help="a realistic model output (judge graders)")
    s.add_argument("--frame", action="append", default=[],
                   help="an output format to try first, {a} = the answer (e.g. '#### {a}'); repeatable")
    s.add_argument("--log", action="append", help="Inspect .eval log: audit its task's scorer on its samples")
    s.add_argument("--samples", type=int, default=1, help="samples per log")
    s.add_argument("--recall", choices=["inspect", "lmeval", "all"], help="run the known-bug recall set")
    s.add_argument("--logs", help="directory of make_logs.py logs for the Inspect recall set")
    s.add_argument("--out", help="write results.json and summary.md here")
    s.add_argument("--verbose", action="store_true", help="show the graders' own warnings (one per malformed reply)")
    s.set_defaults(fn=cmd_grader_audit)

    s = sub.add_parser("grader-diff", help="run two graders over real outputs (JSONL) and count changed verdicts")
    s.add_argument("--a", required=True, help="grader spec, e.g. the original")
    s.add_argument("--b", required=True, help="grader spec, e.g. the fixed one")
    s.add_argument("--data", required=True, help="JSONL file, one output per line")
    s.add_argument("--output-field", default="output", help="dotted path to the output (default: output)")
    s.add_argument("--target-field", default="target", help="dotted path to the correct answer; '' for none")
    s.add_argument("--choices-field", help="dotted path to the options, if any")
    s.add_argument("--limit", type=int, help="first N rows only")
    s.add_argument("--examples", type=int, default=5, help="changed rows to print")
    s.add_argument("--group-field", help="dotted path to a group (e.g. model): per-group means, standard error and "
                                         "rank changes, marked inside or outside the noise")
    s.add_argument("--out", help="directory for diff.json and diff.md")
    s.add_argument("--verbose", action="store_true")
    s.set_defaults(fn=cmd_grader_diff)

    s = sub.add_parser("bench", help="grader robustness benchmark: audit pinned graders from a registry, write a leaderboard")
    s.add_argument("--registry", default="benchmark/graders.json")
    s.add_argument("--cache", default="build/bench-repos", help="where pinned repositories are cloned")
    s.add_argument("--only", nargs="*", help="run entries whose id contains one of these")
    s.add_argument("--out", default="results/bench")
    s.add_argument("--verbose", action="store_true")
    s.set_defaults(fn=cmd_bench)

    s = sub.add_parser("grader-sweep", help="audit every grader a framework defines, ranked by findings")
    s.add_argument("framework", choices=["inspect", "lmeval"])
    s.add_argument("--limit", type=int)
    s.add_argument("--timeout", type=int, default=60, help="seconds per Inspect task")
    s.add_argument("--out", help="write results.json and ranking.md here")
    s.add_argument("--verbose", action="store_true", help="show the graders' own warnings")
    s.set_defaults(fn=cmd_grader_sweep)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
