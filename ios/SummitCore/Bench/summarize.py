"""Print the key numbers of a SummitCore bench report (stdlib only): python3 -I Bench/summarize.py <report.json>"""
import json
import sys


def mb(value):
    return "n/a" if value is None else f"{value / 1_048_576:,.0f} MB"


def main(path):
    r = json.load(open(path))
    print(f"{r['engine']} | {r['machine']} | {r['os']} | network before run: {r['network']}")
    print(f"  model files: {sum(r['model_files'].values()) / 1e9:.2f} GB in {len(r['model_files'])} files")
    for load in r["loads"]:
        print(f"  load {load['model']}: {load['milliseconds']:,} ms, process {mb(load['memory']['process_footprint'])}")
    print(f"  memory loaded: process {mb(r['memory_loaded']['process_footprint'])}, "
          f"peak {mb(r['memory_after_unload']['process_peak_footprint'])}, engines {mb(r['memory_loaded']['engine_bytes'])}; "
          f"after unload {mb(r['memory_after_unload']['process_footprint'])}; available (os_proc_available_memory) "
          f"{mb(r['available_memory_at_start_bytes'])} at start, {mb(r['available_memory_at_end_bytes'])} at end")
    for q in r["requests"]:
        stages = []
        for s in q["stages"]:
            m = s.get("metrics") or {}
            tps = m["generated_tokens"] * 1000 / m["decode_milliseconds"] if m.get("decode_milliseconds") else 0
            stages.append(f"{s['role']} {m.get('prompt_tokens', 0)} tok ({m.get('reused_prompt_tokens', 0)} saved) "
                          f"prefill {m.get('prefill_milliseconds', 0)} ms, {m.get('generated_tokens', 0)} tok "
                          f"{m.get('decode_milliseconds', 0)} ms ({tps:.1f} tok/s){'' if s['valid'] else ' INVALID'}")
        answer = " / ".join(s["result"] for s in q["stages"][1:] or q["stages"])
        print(f"  pass {q['pass']} {q['id']}: {q['end_to_end_milliseconds']:,} ms | {answer[:150]}")
        for line in stages:
            print(f"      {line}")
    if r["failures"]:
        print("  FAILURES:", *r["failures"], sep="\n    ")


if __name__ == "__main__":
    main(sys.argv[1])
