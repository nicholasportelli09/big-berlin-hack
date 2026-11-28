"""Offline tests for the Verda render pipeline: no paid resources, no real credentials.

    /usr/bin/python3 film/remote/tests/test_remote.py            # unit + end-to-end (about 4 minutes)
    /usr/bin/python3 film/remote/tests/test_remote.py Unit       # unit tests only

End-to-end tests run the real verda_run.py against tests/mock_verda.py (the Verda API) and a user-mode sshd on
127.0.0.1 that stands in for the GPU instance; tests/fake_blender.py writes the frames.
"""
import getpass
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REMOTE = os.path.dirname(HERE)
sys.path.insert(0, REMOTE)
sys.path.insert(0, HERE)
import mock_verda  # noqa: E402
import pngcheck  # noqa: E402

PY = sys.executable
RUNNER = os.path.join(REMOTE, "verda_run.py")


class Unit(unittest.TestCase):
    def setUp(self):
        import verda_run
        self.V = verda_run

    def test_creds_env_json_and_names_only_error(self):
        V = self.V
        p = V.parse_creds_text('export VERDA_CLIENT_ID="id-value-1"\nVERDA_CLIENT_SECRET=sec-value-2 # c\n')
        self.assertEqual((p["VERDA_CLIENT_ID"], p["VERDA_CLIENT_SECRET"]), ("id-value-1", "sec-value-2"))
        p = V.parse_creds_text('{"client_id": "id-value-3", "client_secret": "sec-value-4"}')
        self.assertEqual(p["CLIENT_SECRET"], "sec-value-4")
        d = tempfile.mkdtemp()
        path = os.path.join(d, "c.env")
        with open(path, "w") as f:
            f.write("DATACRUNCH_CLIENT_ID=dc-id-555\nUNRELATED=topsecret-999\n")
        os.chmod(path, 0o600)
        with self.assertRaises(V.Refused) as cm:
            V.load_creds(path)
        self.assertIn("DATACRUNCH_CLIENT_ID", str(cm.exception))
        self.assertNotIn("dc-id-555", V.redact(str(cm.exception)))
        self.assertNotIn("topsecret-999", V.redact("leak topsecret-999 here"))

    def test_png_checks(self):
        d = tempfile.mkdtemp()
        good = os.path.join(d, "g.png")
        pngcheck.write_png(good, 64, 36)
        self.assertTrue(pngcheck.check_png(good, 64, 36, deep=True)[0])
        self.assertFalse(pngcheck.check_png(good, 1920, 1080)[0])
        raw = open(good, "rb").read()
        trunc = os.path.join(d, "t.png")
        open(trunc, "wb").write(raw[:-20])
        self.assertFalse(pngcheck.check_png(trunc, 64, 36)[0])
        bad = bytearray(raw)
        bad[60] ^= 0xFF
        badp = os.path.join(d, "b.png")
        open(badp, "wb").write(bytes(bad))
        self.assertFalse(pngcheck.check_png(badp, 64, 36, deep=True)[0])

    def test_plan_and_estimate(self):
        V = self.V
        pkgs = [{"name": "a", "first": 1, "last": 96, "bytes": 5e8, "spf_ref": 120},
                {"name": "b", "first": 1, "last": 24, "bytes": 1e8, "spf_ref": 60}]
        t = {"type": "8RTX6000ADA.80V", "gpus": 8, "family": "RTX6000ADA", "price": 12.98, "prices": {}}
        assign = V.scale_units(V.plan_units(pkgs, 2, 4, lambda p: p["spf_ref"], resume=False), t)
        frames = sorted(f for units in assign for u in units for f in range(u["first"], u["last"] + 1))
        self.assertEqual(len(frames), 120)
        e = V.estimate(assign, t, 12.98, {p["name"]: p for p in pkgs}, V.EST, 4)
        self.assertGreater(e["cost"], 0)
        a1 = V.scale_units(V.plan_units(pkgs, 1, 4, lambda p: p["spf_ref"], resume=False), t)
        e1 = V.estimate(a1, t, 12.98, {p["name"]: p for p in pkgs}, V.EST, 4)
        self.assertAlmostEqual(e1["instances"][0]["gpu_s"], 96 * 120 + 24 * 60)

    def test_ledger_spend(self):
        V = self.V
        run = {"instances": {"h": {"price": 3.6, "start": 0, "end": 100}}, "finished": True}
        self.assertAlmostEqual(V.run_spend(run, now=1000), 0.1)
        self.assertAlmostEqual(V.run_spend(run, now=1000, committed=True), 0.6)
        run = {"instances": {"h": {"price": 3.6, "start": 0, "end": None}}, "finished": False}
        self.assertAlmostEqual(V.run_spend(run, now=1000), 1.0)


class Driver(unittest.TestCase):
    def test_waits_for_uploads_then_renders(self):
        import threading
        base = tempfile.mkdtemp(prefix="drv-")
        tools = os.path.join(base, "tools")
        os.makedirs(tools)
        for fn in ("instance_driver.py", "pngcheck.py", "render_shot.py"):
            shutil.copy(os.path.join(REMOTE, fn), tools)
        fake = os.path.join(base, "fake_blender.py")
        shutil.copy(os.path.join(HERE, "fake_blender.py"), fake)
        os.chmod(fake, 0o755)
        json.dump({"spf": 0.05}, open(os.path.join(base, "fake_blender.json"), "w"))
        units = []
        for shot, n in (("a", 5), ("b", 3)):
            d = os.path.join(base, "pkgs", shot)
            os.makedirs(d)
            open(os.path.join(d, shot + ".blend"), "w").write("x")
            units.append({"shot": shot, "first": 1, "last": n, "blend": os.path.join(d, shot + ".blend"),
                          "out": os.path.join(base, "out", shot), "size": [96, 54], "extra_args": ["--res-pct", "5"],
                          "ready_file": os.path.join(d, ".upload_done")})
        open(units[0]["ready_file"], "w").close()
        jobs = os.path.join(base, "jobs.json")
        json.dump({"base": base, "blender": fake, "render_script": os.path.join(tools, "render_shot.py"),
                   "chunk_frames": 2, "gpus": [0, 1], "units": units}, open(jobs, "w"))
        threading.Timer(2.0, lambda: open(units[1]["ready_file"], "w").close()).start()
        t0 = time.time()
        rc = subprocess.run([PY, os.path.join(tools, "instance_driver.py"), "run", jobs], timeout=60).returncode
        self.assertEqual(rc, 0)
        self.assertGreater(time.time() - t0, 2.0)  # it waited for package b
        st = json.load(open(os.path.join(base, "state", "status.json")))
        self.assertEqual(st["state"], "done")
        for shot, n in (("a", 5), ("b", 3)):
            for f in range(1, n + 1):
                self.assertTrue(pngcheck.check_png(os.path.join(base, "out", shot, "%04d.png" % f), 96, 54)[0])


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class E2E(unittest.TestCase):
    """verda_run.py against the mock API + a local sshd standing in for the instance."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="vr-e2e-")
        k = os.path.join(cls.tmp, "keys")
        os.makedirs(k)
        for name in ("host", "client"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(k, name)], check=True)
        shutil.copy(os.path.join(k, "client.pub"), os.path.join(k, "authorized_keys"))
        cls.port = free_port()
        cfg = os.path.join(k, "sshd_config")
        with open(cfg, "w") as f:
            f.write("Port %d\nListenAddress 127.0.0.1\nHostKey %s\nAuthorizedKeysFile %s\nPasswordAuthentication no\n"
                    "KbdInteractiveAuthentication no\nUsePAM no\nStrictModes no\nPidFile %s\nLogLevel ERROR\n" % (
                        cls.port, os.path.join(k, "host"), os.path.join(k, "authorized_keys"),
                        os.path.join(k, "sshd.pid")))
        cls.sshd = subprocess.Popen(["/usr/sbin/sshd", "-D", "-e", "-f", cfg], stdout=subprocess.DEVNULL,
                                    stderr=open(os.path.join(k, "sshd.log"), "w"))
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", cls.port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.2)
        cls.client_key = os.path.join(k, "client")

    @classmethod
    def tearDownClass(cls):
        cls.sshd.terminate()
        subprocess.run(["pkill", "-f", cls.tmp], capture_output=True)

    def setUp(self):
        self.case = tempfile.mkdtemp(prefix=self._testMethodName[:20] + "-", dir=self.tmp)
        self.assets = os.path.join(self.case, "assets")
        self.remote_base = os.path.join(self.case, "instance")
        for shot, frames in (("shot-01", 6), ("shot-02", 5)):
            d = os.path.join(self.assets, "remote", shot)
            os.makedirs(os.path.join(d, "seq"))
            open(os.path.join(d, shot + ".blend"), "wb").write(os.urandom(4096))
            pngcheck.write_png(os.path.join(d, "seq", "s_0001.png"), 8, 8)
            json.dump({"frames": frames, "est_s_per_frame": 0.05, "est_gpu": "RTX6000ADA"},
                      open(os.path.join(d, "shot.json"), "w"))
        self.fake = os.path.join(self.case, "fake_blender.py")
        shutil.copy(os.path.join(HERE, "fake_blender.py"), self.fake)
        os.chmod(self.fake, 0o755)
        self.creds = os.path.join(self.case, "creds.env")
        with open(self.creds, "w") as f:
            f.write("VERDA_CLIENT_ID=%s\nVERDA_CLIENT_SECRET=%s\n" % (mock_verda.CLIENT_ID, mock_verda.CLIENT_SECRET))
        os.chmod(self.creds, 0o600)
        self.mock = mock_verda.State()
        self.srv = mock_verda.serve(self.mock)
        self.env = dict(os.environ, VERDA_API_BASE="http://127.0.0.1:%d/v1" % self.srv.server_address[1],
                        SUMMIT_ASSETS=self.assets, VERDA_CREDENTIALS=self.creds, VERDA_SSH_KEY=self.client_key,
                        VERDA_TEST_SSH_PORT=str(self.port), VERDA_TEST_SSH_USER=getpass.getuser(),
                        VERDA_TEST_SSH_HOST="127.0.0.1", VERDA_TEST_REMOTE_BASE=self.remote_base,
                        VERDA_TEST_BLENDER=self.fake, VERDA_TEST_GPUS="0,1", VERDA_TEST_SKIP_SETUP="1")
        self.cli(["keys"])

    def tearDown(self):
        self.srv.shutdown()
        subprocess.run(["pkill", "-f", self.case], capture_output=True)

    def fake_cfg(self, **kw):
        json.dump(kw, open(os.path.join(self.case, "fake_blender.json"), "w"))

    def cli(self, args, timeout=300):
        return subprocess.run([PY, RUNNER] + args, env=self.env, capture_output=True, text=True, timeout=timeout)

    def start(self, args):
        return subprocess.Popen([PY, RUNNER] + args, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True)

    RUN = ["run", "--shots", "01", "02", "--gpu", "2RTX6000ADA.20V", "--count", "1", "--yes", "--res-pct", "5",
           "--poll", "1", "--sync-every", "2", "--boot-min", "0.1", "--setup-min", "0.1"]

    def ours_alive(self):
        return [i for i in self.mock.instances.values() if i["hostname"].startswith("summit-film-")
                and i["status"] not in ("discontinued", "deleted")]

    def ledger(self):
        return json.load(open(os.path.join(self.assets, "remote", "spend.json")))

    def assert_clean(self):
        self.assertEqual(self.ours_alive(), [])
        self.assertIn("other-1", self.mock.instances)  # the non-summit instance is untouched
        self.assertNotIn("other-1", [d["id"] for d in self.mock.deletes])
        names = [v["name"] for v in self.mock.volumes.values()]
        self.assertFalse([n for n in names if n.startswith("summit-film-")], names)
        for d in self.mock.deletes:
            self.assertTrue(d["delete_permanently"])
            self.assertTrue(d["volume_ids"])

    def test_happy_path_with_retry(self):
        self.fake_cfg(spf=0.1, fail_once="shot-01:3")
        p = self.cli(self.RUN + ["--budget-usd", "5", "--png", "02"])
        out = p.stdout + p.stderr
        if os.environ.get("SHOW_OUT"):
            print(out)
        self.assertEqual(p.returncode, 0, out[-3000:])
        for shot, n, ext, other in (("shot-01", 6, "jpg", "png"), ("shot-02", 5, "png", "jpg")):
            d = os.path.join(self.assets, "renders", "cloud", shot)
            for f in range(1, n + 1):
                path = os.path.join(d, "%04d.%s" % (f, ext))
                self.assertTrue(pngcheck.check_image(path, 96, 54, deep=True)[0], path)
            self.assertFalse([x for x in os.listdir(d) if x.endswith("." + other)], "only .%s in %s" % (ext, d))
        remote_out = os.path.join(self.remote_base, "out", "shot-01")
        self.assertEqual(len([x for x in os.listdir(remote_out) if x.endswith(".png")]), 6)  # PNGs stay remote
        self.assertEqual(len(self.mock.deploys), 1)
        dep = self.mock.deploys[0]
        self.assertTrue(dep["hostname"].startswith("summit-film-"))
        self.assertEqual(dep["image"], "24.04.cuda13.4")
        self.assertIn("shutdown -h", dep["startup_script"])
        self.assertEqual(dep["tags"][0]["key"], "summit-film")
        self.assert_clean()
        led = self.ledger()
        (run,) = led["runs"].values()
        self.assertTrue(run["finished"])
        self.assertGreater(run["spend_usd"], 0)
        self.assertIn("teardown confirmed", out)
        self.assertNotIn(mock_verda.CLIENT_SECRET, out)
        self.assertNotIn(mock_verda.TOKEN, out)
        logs = os.listdir(os.path.join(self.remote_base, "state", "logs"))
        self.assertTrue(any("_try1" in l for l in logs), logs)  # the simulated failure was retried

    def test_refusals_create_nothing(self):
        p = self.cli(["run", "--shots", "01", "--gpu", "1RTX6000ADA.10V", "--yes"])
        self.assertEqual(p.returncode, 2, p.stdout)
        self.assertIn("--budget-usd", p.stdout)
        p = self.cli(["run", "--shots", "01", "--gpu", "1RTX6000ADA.10V", "--yes", "--budget-usd", "0.01"])
        self.assertEqual(p.returncode, 2, p.stdout)
        os.makedirs(os.path.join(self.assets, "remote"), exist_ok=True)
        json.dump({"cap_usd": 50, "runs": {"old": {"finished": True, "instances": {
            "h": {"price": 299.4, "start": 0, "end": 600}}}}}, open(os.path.join(self.assets, "remote",
                                                                                 "spend.json"), "w"))
        p = self.cli(["run", "--shots", "01", "--gpu", "1RTX6000ADA.10V", "--yes", "--budget-usd", "30"])
        self.assertEqual(p.returncode, 2, p.stdout)
        self.assertIn("ledger: $49.90 counted against", p.stdout)
        self.assertEqual(self.mock.deploys, [])

    def test_sigint_deletes(self):
        self.fake_cfg(spf=1.0)
        json.dump({"frames": 40, "est_s_per_frame": 0.5}, open(os.path.join(self.assets, "remote", "shot-01",
                                                                            "shot.json"), "w"))
        proc = self.start(self.RUN + ["--budget-usd", "5"])
        t0 = time.time()
        while time.time() - t0 < 120:
            if os.path.isdir(os.path.join(self.remote_base, "out", "shot-01")) and \
                    len(os.listdir(os.path.join(self.remote_base, "out", "shot-01"))) > 3:
                break
            time.sleep(0.5)
        proc.send_signal(signal.SIGINT)
        out, _ = proc.communicate(timeout=180)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("signal SIGINT", out)
        self.assert_clean()
        self.assertTrue(list(self.ledger()["runs"].values())[0]["finished"])

    def test_watchdog_and_projection_stop(self):
        self.mock.price = 36.0  # $0.01 per second: the 2-minute teardown reserve is $1.20
        self.fake_cfg(spf=1.0)
        json.dump({"frames": 200, "est_s_per_frame": 0.01}, open(os.path.join(self.assets, "remote", "shot-01",
                                                                             "shot.json"), "w"))
        args = ["run", "--shots", "01", "--gpu", "1RTX6000ADA.10V", "--count", "1", "--yes", "--res-pct", "5",
                "--poll", "1", "--sync-every", "2", "--boot-min", "0.1", "--setup-min", "0.1", "--teardown-min",
                "0.01", "--chunk-overhead-s", "0", "--png-mb", "0.001", "--jpg-mb", "0.001", "--billing-block-min", "0.05",
                "--budget-usd", "2"]
        p = self.cli(args + ["--no-projection-abort"], timeout=400)
        self.assertNotEqual(p.returncode, 0, p.stdout[-2000:])
        self.assertIn("spend watchdog", p.stdout, p.stdout[-3000:])
        self.assert_clean()
        run = list(self.ledger()["runs"].values())[0]
        self.assertLess(run["spend_usd"], 2.0)
        # projection abort: same setup, stops as soon as the measured speed projects past the limit
        p = self.cli(args, timeout=400)
        self.assertIn("projected spend", p.stdout, p.stdout[-3000:])
        self.assert_clean()

    def test_reaper_deletes_after_kill9(self):
        self.fake_cfg(spf=1.0)
        json.dump({"frames": 60, "est_s_per_frame": 0.5}, open(os.path.join(self.assets, "remote", "shot-01",
                                                                            "shot.json"), "w"))
        proc = self.start(self.RUN + ["--budget-usd", "5"])
        t0 = time.time()
        while time.time() - t0 < 120 and not any(i["status"] == "running" for i in self.ours_alive()):
            time.sleep(0.5)
        time.sleep(3)
        proc.kill()
        proc.wait()
        t0 = time.time()
        while time.time() - t0 < 120 and self.ours_alive():
            time.sleep(1)
        self.assert_clean()
        time.sleep(2)
        self.assertTrue(list(self.ledger()["runs"].values())[0]["finished"])

    def test_spot_eviction_resumes_on_new_instance(self):
        import threading
        self.fake_cfg(spf=0.5)
        json.dump({"frames": 24, "est_s_per_frame": 0.5}, open(os.path.join(self.assets, "remote", "shot-01",
                                                                            "shot.json"), "w"))
        cloud = os.path.join(self.assets, "renders", "cloud", "shot-01")

        def evict():
            t0 = time.time()
            while time.time() - t0 < 120:
                if os.path.isdir(cloud) and len([f for f in os.listdir(cloud) if f.endswith(".jpg")]) >= 3:
                    break
                time.sleep(0.3)
            subprocess.run(["pkill", "-f", self.remote_base], capture_output=True)
            subprocess.run(["pkill", "-f", self.fake], capture_output=True)
            shutil.rmtree(self.remote_base, ignore_errors=True)
            with self.mock.lock:
                for i in self.mock.instances.values():
                    if i["hostname"].startswith("summit-film-") and i["status"] == "running":
                        i["status"] = "discontinued"
                        for vid in i["volume_ids"]:
                            self.mock.volumes.pop(vid, None)
            self.evicted_at = len(os.listdir(cloud))

        th = threading.Thread(target=evict, daemon=True)
        th.start()
        p = self.cli(["run", "--shots", "01", "--spot"] + self.RUN[4:] + ["--budget-usd", "5"])
        th.join(5)
        if os.environ.get("SHOW_OUT"):
            print(p.stdout)
        self.assertEqual(p.returncode, 0, p.stdout[-3000:])
        self.assertIn("spot eviction", p.stdout)
        self.assertEqual(len(self.mock.deploys), 2)
        self.assertTrue(all(d["is_spot"] for d in self.mock.deploys))
        self.assertIn("-r1-", self.mock.deploys[1]["hostname"])
        for f in range(1, 25):
            self.assertTrue(pngcheck.check_image(os.path.join(cloud, "%04d.jpg" % f), 96, 54, deep=True)[0], f)
        self.assert_clean()

    def test_cleanup_only_ours(self):
        self.mock.instances["s1"] = {"id": "s1", "hostname": "summit-film-20260101-000000-1", "status": "running",
                                     "ip": "127.0.0.1", "instance_type": "1RTX6000ADA.10V", "location": "FIN-01",
                                     "price_per_hour": 1.6, "volume_ids": ["v1"], "os_volume_id": "v1", "tags": [],
                                     "description": "", "created_at": "x"}
        self.mock.volumes["v1"] = {"id": "v1", "name": "summit-film-20260101-000000-1-os", "status": "attached",
                                   "size": 100, "instance_id": "s1"}
        self.mock.volumes["v2"] = {"id": "v2", "name": "summit-film-stray-os", "status": "detached", "size": 50,
                                   "instance_id": None}
        p = self.cli(["cleanup"])
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assert_clean()
        self.assertIn("no summit-film instance or volume is left", p.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
