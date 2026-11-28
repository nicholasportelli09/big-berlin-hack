#!/usr/bin/env python3
"""Runs ON the GPU instance: renders a job list over every GPU (one Blender per GPU) and reports progress.

    python3 instance_driver.py start  JOBS.json   # runs `run` detached in its own session, returns at once
    python3 instance_driver.py run    JOBS.json   # the render loop itself (blocks)
    python3 instance_driver.py report JOBS.json [--since N]   # one JSON status line for the runner
    python3 instance_driver.py stop   JOBS.json   # SIGTERM the driver (it stops its Blender children)

JOBS.json: {"base": "/root/summit", "blender": "/opt/blender/blender", "render_script": ".../render_shot.py",
            "chunk_frames": 4, "max_retries": 1, "gpus": null | [0, 1],
            "units": [{"shot": "shot-01", "blend": ".../shot-01.blend", "first": 1, "last": 36,
                       "out": "/root/summit/out/shot-01", "samples": null, "extra_args": []}]}

- GPUs from `nvidia-smi` unless JOBS.json lists them; each worker thread runs Blender with
  CUDA_VISIBLE_DEVICES=<its GPU> on the next chunk of frames (a shared queue, so fast GPUs take more).
- A failed chunk is retried once on any GPU; exit codes 3/4/5 (no GPU, missing files, wrong engine) are fatal
  for that shot and are not retried. Frames already present and valid are skipped (resume).
- State in BASE/state/: status.json (rewritten every few seconds), progress.jsonl (one line per frame),
  logs/<shot>_<first>-<last>_gpu<i>_try<k>.log (full Blender output).
- Exit 0 when every frame exists, 1 otherwise. SIGTERM stops the Blender children.
"""
import collections
import json
import os
import signal
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pngcheck import check_jpeg, check_png  # noqa: E402

FATAL_CODES = {3: "no GPU", 4: "missing files / linked libraries", 5: "engine or camera problem"}


def load(path):
    with open(path) as f:
        return json.load(f)


def write_json_atomic(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, sort_keys=True)
    os.replace(tmp, path)


def detect_gpus():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=index,name,memory.total", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    gpus = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if parts and parts[0].isdigit():
            gpus.append({"index": int(parts[0]), "name": parts[1] if len(parts) > 1 else "",
                         "memory": parts[2] if len(parts) > 2 else ""})
    return gpus


def frame_size(unit):
    w, h = unit.get("size") or (None, None)
    return w, h


def frame_ok(unit, f):
    """Rendered (valid PNG) and, when the unit downloads JPEGs, converted (valid ####.jpg)."""
    w, h = frame_size(unit)
    if not check_png(os.path.join(unit["out"], "%04d.png" % f), w, h)[0]:
        return False
    return not unit.get("jpeg") or check_jpeg(os.path.join(unit["out"], "%04d.jpg" % f), w, h)[0]


def missing_frames(unit):
    return [f for f in range(unit["first"], unit["last"] + 1) if not frame_ok(unit, f)]


def make_chunks(unit, frames, size):
    """Group missing frames into runs of consecutive frames, at most `size` long."""
    chunks, run = [], []
    for f in frames:
        if run and (f != run[-1] + 1 or len(run) >= size):
            chunks.append((run[0], run[-1]))
            run = []
        run.append(f)
    if run:
        chunks.append((run[0], run[-1]))
    return [{"unit": unit, "first": a, "last": b, "tries": 0} for a, b in chunks]


class Driver:
    def __init__(self, jobs_path):
        self.jobs_path = jobs_path
        self.jobs = load(jobs_path)
        self.base = self.jobs["base"]
        self.state_dir = os.path.join(self.base, "state")
        self.log_dir = os.path.join(self.state_dir, "logs")
        os.makedirs(self.log_dir, exist_ok=True)
        self.lock = threading.Lock()
        self.queue = collections.deque()
        self.inflight = {}
        self.failed = []
        self.fatal_shots = {}
        self.retries = 0
        self.frames_done = 0
        self.procs = {}
        self.stopping = False
        self.started = time.time()
        self.progress = open(os.path.join(self.state_dir, "progress.jsonl"), "a")

    def status(self, state):
        with self.lock:
            obj = {
                "state": state, "pid": os.getpid(), "started": self.started, "updated": time.time(),
                "gpus": self.gpus, "frames_total": self.frames_total, "frames_done_this_run": self.frames_done,
                "queue": len(self.queue), "retries": self.retries,
                "inflight": {str(g): "%s %04d-%04d" % (c["unit"]["shot"], c["first"], c["last"])
                             for g, c in self.inflight.items()},
                "failed": self.failed, "fatal_shots": self.fatal_shots,
            }
        write_json_atomic(os.path.join(self.state_dir, "status.json"), obj)

    def heartbeat(self):
        while not self.finished.wait(5):
            self.status("running")

    def run_chunk(self, gpu, chunk):
        u = chunk["unit"]
        cmd = [self.jobs["blender"], "-b", u["blend"], "--python-exit-code", "2", "-P", self.jobs["render_script"],
               "--", "--frames", str(chunk["first"]), str(chunk["last"]), "--out", u["out"], "--skip-existing"]
        if u.get("samples"):
            cmd += ["--samples", str(u["samples"])]
        if u.get("jpeg"):
            cmd += ["--jpeg", str(u["jpeg"])]
        cmd += [str(x) for x in u.get("extra_args", [])]
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu))
        log_path = os.path.join(self.log_dir, "%s_%04d-%04d_gpu%s_try%d.log" % (
            u["shot"], chunk["first"], chunk["last"], gpu, chunk["tries"]))
        os.makedirs(u["out"], exist_ok=True)
        with open(log_path, "w") as log:
            log.write("$ CUDA_VISIBLE_DEVICES=%s %s\n" % (gpu, " ".join(cmd)))
            log.flush()
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True,
                                 bufsize=1, cwd=os.path.dirname(u["blend"]) or None, start_new_session=True)
            with self.lock:
                self.procs[gpu] = p
            for line in p.stdout:
                log.write(line)
                if line.startswith("RENDER_FRAME "):
                    try:
                        rec = json.loads(line[len("RENDER_FRAME "):])
                    except ValueError:
                        continue
                    rec.update({"t": round(time.time(), 1), "gpu": gpu, "shot": u["shot"]})
                    with self.lock:
                        self.frames_done += 1
                        self.progress.write(json.dumps(rec, sort_keys=True) + "\n")
                        self.progress.flush()
            rc = p.wait()
            log.write("\n[driver] exit code %d\n" % rc)
        with self.lock:
            self.procs.pop(gpu, None)
        return rc, log_path

    def next_chunk(self):
        """First queued chunk whose package has finished uploading (unit["ready_file"] exists)."""
        for i, c in enumerate(self.queue):
            rf = c["unit"].get("ready_file")
            if not rf or os.path.exists(rf):
                del self.queue[i]
                return c
        return None

    def worker(self, gpu):
        while True:
            with self.lock:
                if self.stopping or not self.queue:
                    return
                chunk = self.next_chunk()
                if chunk is not None and chunk["unit"]["shot"] in self.fatal_shots:
                    continue
                if chunk is not None:
                    self.inflight[gpu] = chunk
            if chunk is None:  # the remaining packages are still uploading
                time.sleep(3)
                continue
            rc, log_path = self.run_chunk(gpu, chunk)
            u = chunk["unit"]
            done = all(frame_ok(u, f) for f in range(chunk["first"], chunk["last"] + 1))
            with self.lock:
                self.inflight.pop(gpu, None)
                if self.stopping:
                    return
                if rc == 0 and done:
                    continue
                desc = {"shot": u["shot"], "first": chunk["first"], "last": chunk["last"], "rc": rc,
                        "gpu": gpu, "log": log_path}
                if rc in FATAL_CODES:
                    desc["why"] = FATAL_CODES[rc]
                    self.fatal_shots[u["shot"]] = desc
                    self.failed.append(desc)
                elif chunk["tries"] < self.jobs.get("max_retries", 1):
                    chunk["tries"] += 1
                    self.retries += 1
                    self.queue.appendleft(chunk)
                else:
                    desc["why"] = "failed after %d tries" % (chunk["tries"] + 1)
                    self.failed.append(desc)

    def stop(self, *_):
        with self.lock:
            self.stopping = True
            procs = list(self.procs.values())
        for p in procs:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except OSError:
                pass

    def run(self):
        signal.signal(signal.SIGTERM, self.stop)
        signal.signal(signal.SIGINT, self.stop)
        self.gpus = self.jobs.get("gpus")
        if self.gpus is None:
            self.gpus = [g["index"] for g in detect_gpus()]
        self.frames_total = sum(u["last"] - u["first"] + 1 for u in self.jobs["units"])
        self.finished = threading.Event()
        if not self.gpus:
            self.failed.append({"why": "no NVIDIA GPU visible (nvidia-smi)"})
            self.status("failed")
            return 1
        for u in self.jobs["units"]:
            self.queue.extend(make_chunks(u, missing_frames(u), int(self.jobs.get("chunk_frames", 4))))
        self.status("running")
        hb = threading.Thread(target=self.heartbeat, daemon=True)
        hb.start()
        workers = [threading.Thread(target=self.worker, args=(g,), daemon=True) for g in self.gpus]
        for t in workers:
            t.start()
        for t in workers:
            while t.is_alive():
                t.join(1)
        self.finished.set()
        missing = sum(len(missing_frames(u)) for u in self.jobs["units"])
        state = "stopped" if self.stopping else ("done" if missing == 0 else "failed")
        with self.lock:
            if missing and not self.failed and not self.stopping:
                self.failed.append({"why": "%d frames missing after all chunks ran" % missing})
        self.status(state)
        return 0 if state == "done" else 1


def report(jobs_path, since):
    jobs = load(jobs_path)
    state_dir = os.path.join(jobs["base"], "state")
    try:
        st = load(os.path.join(state_dir, "status.json"))
    except (OSError, ValueError):
        st = {"state": "not-started"}
    alive = False
    pid = st.get("pid")
    if pid:
        try:
            os.kill(pid, 0)
            alive = True
        except OSError:
            alive = False
    if st.get("state") in ("running", "starting") and not alive:
        st["state"] = "dead"
    lines = []
    try:
        with open(os.path.join(state_dir, "progress.jsonl")) as f:
            for i, line in enumerate(f):
                if i >= since and line.strip():
                    lines.append(json.loads(line))
    except (OSError, ValueError):
        pass
    per_shot = {}
    for u in jobs["units"]:
        n = sum(1 for f in range(u["first"], u["last"] + 1) if frame_ok(u, f))
        tot = per_shot.setdefault(u["shot"], [0, 0])
        tot[0] += n
        tot[1] += u["last"] - u["first"] + 1
    st.update({"alive": alive, "progress": lines, "next": since + len(lines), "per_shot": per_shot,
               "now": time.time()})
    print(json.dumps(st, sort_keys=True))


def start(jobs_path):
    """Start `run` detached (own session) and return at once; refuses a second live driver."""
    jobs = load(jobs_path)
    state_dir = os.path.join(jobs["base"], "state")
    os.makedirs(state_dir, exist_ok=True)
    status_path = os.path.join(state_dir, "status.json")
    try:
        st = load(status_path)
        if st.get("state") in ("running", "starting") and st.get("pid"):
            os.kill(st["pid"], 0)
            print("driver already running (pid %s)" % st["pid"])
            return 0
    except (OSError, ValueError):
        pass
    log = open(os.path.join(state_dir, "driver.log"), "a")
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "run", os.path.abspath(jobs_path)],
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True, close_fds=True)
    write_json_atomic(status_path, {"state": "starting", "pid": p.pid, "started": time.time(),
                                    "updated": time.time()})
    print("driver started (pid %d)" % p.pid)
    return 0


def stop(jobs_path):
    jobs = load(jobs_path)
    try:
        st = load(os.path.join(jobs["base"], "state", "status.json"))
        os.kill(st["pid"], signal.SIGTERM)
        print("driver %s stopped" % st["pid"])
    except (OSError, ValueError, KeyError):
        print("no live driver")
    return 0


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("run", "report", "start", "stop"):
        print(__doc__)
        return 2
    if sys.argv[1] == "run":
        return Driver(sys.argv[2]).run()
    if sys.argv[1] == "start":
        return start(sys.argv[2])
    if sys.argv[1] == "stop":
        return stop(sys.argv[2])
    since = int(sys.argv[sys.argv.index("--since") + 1]) if "--since" in sys.argv else 0
    report(sys.argv[2], since)
    return 0


if __name__ == "__main__":
    sys.exit(main())
