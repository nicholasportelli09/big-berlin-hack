"""Print the key numbers of SUMMIT benchmark JSONL lines (stdlib only).

  python3 -I Benchmarks/summarize.py results/<file>.jsonl [--requests | --all-requests]
"""
from __future__ import annotations

import json
import sys


def mb(value: int | None) -> str:
    return "n/a" if value is None else f"{value / 1_048_576:,.0f} MB"


def ms(value: float | None) -> str:
    return "n/a" if value is None else f"{value:,.0f} ms"


def show(report: dict, requests: bool) -> None:
    total = report["total"]
    print(f"{report['label']} | {report['machine']} | {report['os']} | {report['runtime']} | {report['mode']}")
    print(f"  all configured models loaded together: {report['all_configured_models_loaded_together']}, "
          f"projector preloaded: {report['projector_preloaded']}")
    for item in report["model_files"]:
        print(f"  file {item['path']}: {item['bytes']:,} B ({', '.join(item['roles'])})")
    print(f"  model bytes {total['model_bytes']:,} | cold load {ms(total['load_ms'])} | "
          f"footprint after load {mb(total.get('phys_footprint_after_load_bytes'))} | "
          f"peak footprint {mb(total.get('peak_phys_footprint_bytes'))} | "
          f"lifetime peak {mb(total.get('process_lifetime_peak_phys_footprint_bytes'))} | "
          f"cached prefix states {mb(total.get('cached_prefix_state_bytes'))}")
    if total.get("available_memory_at_start_bytes") is not None:
        print(f"  available memory (os_proc_available_memory) at start {mb(total['available_memory_at_start_bytes'])}, "
              f"at end {mb(total.get('available_memory_at_end_bytes'))}")
    tps = total.get("tokens_per_second")
    pps = total.get("prefill_tokens_per_second")
    print(f"  first token from cold start {ms(total.get('first_token_ms'))} | median request TTFT "
          f"{ms(total.get('median_request_first_token_ms'))} | median latency {ms(total.get('median_latency_ms'))} | "
          f"decode {tps and f'{tps:.1f}'} tok/s | prefill {pps and f'{pps:.0f}'} tok/s")
    print(f"  requests {len(report['requests'])}, failed {total['failed_requests']}"
          + (f", exact match {total['correct_requests']}/{total['scored_requests']} = {total['exact_match']:.3f}"
             if total.get("scored_requests") else ""))
    for group, score in sorted(total.get("per_group", {}).items()):
        print(f"    {group}: {score}")
    if not requests:
        return
    shown = report["requests"] if requests == "all" else report["requests"][:40]
    if len(shown) < len(report["requests"]):
        print(f"  (first {len(shown)} of {len(report['requests'])} requests; --all-requests prints every one)")
    for request in shown:
        stages = ", ".join(
            f"{s['role']}[{s['model_source']}] {s['prompt_tokens']}+{s['generated_tokens']} tok "
            f"{s['prefill_ms']:.0f}+{s['decode_ms']:.0f} ms" for s in request["stages"])
        mark = {True: "ok ", False: "MISS", None: "   "}[request.get("correct")]
        answer = request.get("calls") or request.get("text") or request.get("labels")
        print(f"  {mark} {request['id']}: {request['latency_ms']:,.0f} ms, TTFT {ms(request.get('first_token_ms'))} | "
              f"{json.dumps(answer, ensure_ascii=False)[:160]}"
              + (f" | ERROR {request['error']}" if request.get("error") else ""))
        print(f"       {stages}")


def main(paths: list[str]) -> int:
    requests = "all" if "--all-requests" in paths else "--requests" in paths
    for path in [p for p in paths if not p.startswith("--")]:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    show(json.loads(line), requests)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
