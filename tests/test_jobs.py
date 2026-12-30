"""jobs.py and scripts/dirai_job.py: local jobs (started, adopted), Modal calls (with a stand-in for
the poll helper's Python) and the ids a run's output names."""
import json
import os
import stat
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests import util

import claude_run
import jobs

DIRAI_JOB = os.path.join(util.TOOL, "scripts", "dirai_job.py")
sys.path.insert(0, os.path.dirname(DIRAI_JOB))
import dirai_job  # noqa: E402
FC1, FC2 = "fc-01M802JHKV6EGWE1TXR87GA3JQ", "fc-01M7PHV030SQH3BHPVV2BCYB2S"


def wait_for(cond, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


class JobIds(unittest.TestCase):
    def test_ids_of_every_kind(self):
        text = ("Submitted batch job 123\nSubmitted local job L4 (pid 99): bash x.sh\n"
                '{"video_id": "v", "spawned": "%s"}\nSubmitted batch job 123\n' % FC1)
        self.assertEqual(claude_run.job_ids(text), ["123", "L4", FC1])
        self.assertEqual([jobs.kind(i) for i in ("123", "L4", FC1)], ["slurm", "local", "modal"])
        self.assertEqual(jobs.base_id("12_[3-4]"), "12")

    def test_only_command_output_names_jobs(self):
        """The loop of 2026-12-08: an automatic "Jobs finished: fc-..." message (the next run's prompt), the
        agent's reply quoting the id, and a file it read must not start a new wait; a command's output does."""
        def line(role, content):
            return json.dumps({"type": role, "message": {"role": role, "content": content}})
        text = "\n".join([
            line("user", "(Automatic message) Jobs finished:\n%s  (no record)" % FC1),
            line("assistant", [{"type": "text", "text": "That %s is not mine." % FC1},
                               {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "sbatch x"}},
                               {"type": "tool_use", "id": "t2", "name": "Read", "input": {"file_path": "log"}}]),
            line("user", [{"type": "tool_result", "tool_use_id": "t1", "content": "Submitted batch job 77"},
                          {"type": "tool_result", "tool_use_id": "t2", "content": "old call %s" % FC2}]),
            line("assistant", [{"type": "tool_use", "id": "t3", "name": "Bash", "input": {"command": "spawn"}}]),
            line("user", [{"type": "tool_result", "tool_use_id": "t3",
                           "content": [{"type": "text", "text": '{"spawned": "%s"}' % FC2}]}])])
        self.assertEqual(claude_run.job_ids(claude_run.command_output(text)), ["77", FC2])


class BgGuard(unittest.TestCase):
    """scripts/bg_guard.py, the PreToolUse hook of every Claude run: no background work but tracked jobs."""
    GUARD = os.path.join(util.TOOL, "scripts", "bg_guard.py")

    def hook(self, command, **extra):
        inp = dict(command=command, **extra)
        out = subprocess.run([sys.executable, self.GUARD], input=json.dumps({"tool_name": "Bash", "tool_input": inp}),
                             stdout=subprocess.PIPE, universal_newlines=True, timeout=20).stdout
        return json.loads(out)["hookSpecificOutput"] if out.strip() else None

    def test_tokens_before_python_38(self):
        # the hand split used before 3.8 (whitespace_split ignores punctuation_chars there) gives the same tokens
        import importlib.util
        spec = importlib.util.spec_from_file_location("bg_guard", self.GUARD)
        g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
        self.assertEqual(g.tokens("(python3 fit.py)&", old=True), ["(", "python3", "fit.py", ")", "&"])
        if sys.version_info < (3, 8):
            return   # the other way is the one that is wrong here: nothing to compare with
        for cmd in ("(python3 fit.py)&", "nohup python3 /a/b-c/fit.py --n=3 > fit.log 2>&1 &", "a&&b||c;d|e",
                    "bash -c 'sleep 100 &'", "echo \"a & b\" x\\ y", "cd /a/b && env X=1 nohup x",
                    "python3 a.py; disown", "ls ~/x*.py $HOME {a,b} @x %y ^z !w ?v", "cat <<< 'x' >> f &> g"):
            self.assertEqual(g.tokens(cmd, old=True), g.tokens(cmd, old=False), cmd)

    def test_refuses_background_work(self):
        for cmd in ("nohup python3 fit.py > fit.log 2>&1 &", "python3 fit.py &", "setsid python3 fit.py",
                    "cd /a/b && nohup bash run.sh", "env X=1 nohup x", "sleep 100 & echo started",
                    "bash -c 'sleep 100 &'", "screen -dmS fit python3 fit.py", "tmux new -d -s fit x",
                    "(python3 fit.py)&", "python3 a.py; disown"):
            out = self.hook(cmd)
            self.assertIsNotNone(out, cmd)
            self.assertEqual(out["permissionDecision"], "deny")
            self.assertIn("dirai_job.py run", out["permissionDecisionReason"])
        self.assertIn("bash -c 'python3 fit.py > fit.log 2>&1'",
                      self.hook("nohup python3 fit.py > fit.log 2>&1 &")["permissionDecisionReason"])
        self.assertIn("run_in_background", self.hook("sleep 1", run_in_background=True)["permissionDecisionReason"])

    def test_lets_foreground_commands_through(self):
        for cmd in ("python3 fit.py > log 2>&1", "a && b || c", "echo 'a & b'", "grep nohup notes.txt",
                    "a & b & wait", "ls &> /dev/null", "cat x |& tee y", "git log --format='%h & %s'",
                    "python3 %s run -- python3 fit.py" % dirai_job.__file__, "sbatch run.sh", "echo \"unclosed"):
            self.assertIsNone(self.hook(cmd), cmd)


@unittest.skipUnless(os.path.isdir("/proc"), "needs /proc")
class LocalJobs(unittest.TestCase):
    def setUp(self):
        self.agent = os.path.join(util.new_tree("jobs-" + self.id().rsplit(".", 1)[1]), "a")
        os.makedirs(self.agent)
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
                p.wait()

    def test_dirai_job_run_to_failure(self):
        env = dict(os.environ, DIRAI_AGENT_DIR=self.agent)
        out = subprocess.run([sys.executable, DIRAI_JOB, "run", "--name", "fit", "--",
                              "bash", "-c", "echo start; sleep 1; echo BAD FIT; exit 3"],
                             cwd=self.agent, env=env, stdout=subprocess.PIPE, timeout=20).stdout.decode()
        self.assertEqual(claude_run.job_ids(out), ["L1"], out)
        running = jobs.agent_jobs(self.agent, slurm_jobs=[])
        self.assertEqual([(j["id"], j["kind"], j["state"], j["sub"]) for j in running], [("L1", "local", "RUNNING", ".")])
        self.assertTrue(wait_for(lambda: jobs.local_exit(self.agent, "L1")))
        self.assertEqual(jobs.agent_jobs(self.agent, slurm_jobs=[]), [])
        rep = jobs.report(["L1"], self.agent)
        self.assertIn("L1  fit  FAILED", rep)
        self.assertIn("exit 3", rep)
        self.assertIn("BAD FIT", rep)
        # list and a second id
        out = subprocess.run([sys.executable, DIRAI_JOB, "run", "--", "sleep", "30"], cwd=self.agent, env=env,
                             stdout=subprocess.PIPE, timeout=20).stdout.decode()
        self.assertIn("Submitted local job L2", out)
        listed = [json.loads(l) for l in subprocess.run([sys.executable, DIRAI_JOB, "list"], cwd=self.agent, env=env,
                                                        stdout=subprocess.PIPE).stdout.decode().splitlines()]
        self.assertEqual([(x["id"], x["state"]) for x in listed], [("L1", "FAILED"), ("L2", "RUNNING")])
        out = subprocess.run([sys.executable, DIRAI_JOB, "cancel", "L2"], cwd=self.agent, env=env,
                             stdout=subprocess.PIPE).stdout.decode()
        self.assertIn("stopped", out)
        out = subprocess.run([sys.executable, DIRAI_JOB, "run", "--name", "sweep", "--", "sleep", "30"], cwd=self.agent,
                             env=env, stdout=subprocess.PIPE, timeout=20).stdout.decode()
        self.assertIn("L3", out)
        import slurm
        with mock.patch.object(slurm, "active_jobs", lambda: []):
            bar = slurm.status_bar(self.agent)
        self.assertIn("<code>L3</code> sweep &middot; local &middot; RUNNING", bar)
        jobs.cancel("L3", self.agent)
        self.assertTrue(wait_for(lambda: jobs.local_state(self.agent, jobs.find("L2", [self.agent])[1]) != "RUNNING"))

    def test_memory_cap_kills_the_job_not_the_machine(self):
        if subprocess.run(["systemd-run", "--user", "--scope", "--quiet", "true"], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode if os.path.exists("/usr/bin/systemd-run") else 1:
            self.skipTest("no systemd-run --user")
        env = dict(os.environ, DIRAI_AGENT_DIR=self.agent)
        hog = "b = bytearray(300 << 20); print('allocated')"
        for mem, want in (("100M", "FAILED"), ("none", "COMPLETED")):
            out = subprocess.run([sys.executable, DIRAI_JOB, "run", "--mem", mem, "--", sys.executable, "-c", hog],
                                 cwd=self.agent, env=env, stdout=subprocess.PIPE, timeout=20).stdout.decode()
            jid = claude_run.job_ids(out)[0]
            self.assertTrue(wait_for(lambda: jobs.local_exit(self.agent, jid), 30))
            rep = jobs.report([jid], self.agent)
            self.assertIn(want, rep, rep)
        self.assertIn("memory cap (100M)", jobs.report(["L1"], self.agent))
        self.assertEqual(dirai_job.mem_limit("2G"), 2 << 30)
        self.assertIsNone(dirai_job.mem_limit("none"))
        self.assertGreater(dirai_job.mem_limit("50%"), 0)

    def test_adopts_a_detached_process_once(self):
        since = time.time() - 1
        p = subprocess.Popen(["sleep", "30"], cwd=self.agent, start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.procs.append(p)
        other = os.path.join(os.path.dirname(self.agent), "b")
        os.makedirs(other)
        q = subprocess.Popen(["sleep", "30"], cwd=other, start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.procs.append(q)                     # another folder's: not this agent's
        wait_for(lambda: jobs.proc_start(p.pid) is not None)
        self.assertEqual(jobs.adopt_strays(self.agent, since), ["L1"])
        self.assertEqual(jobs.adopt_strays(self.agent, since), [])          # already recorded
        rec = jobs.find("L1", [self.agent])[1]
        self.assertEqual((rec["pid"], rec["adopted"]), (p.pid, True))
        self.assertEqual(jobs.local_state(self.agent, rec), "RUNNING")
        self.assertEqual(jobs.adopt_strays(self.agent, time.time() + 5), [])  # started before the run: no
        p.kill()
        p.wait()
        self.assertEqual(jobs.local_state(self.agent, rec), "ENDED")
        self.assertIn("no exit code (adopted process", jobs.report(["L1"], self.agent))

    def test_reused_pid_is_not_alive(self):
        self.assertFalse(jobs.alive(os.getpid(), "1"))
        self.assertTrue(jobs.alive(os.getpid(), jobs.proc_start(os.getpid())))


class ModalJobs(unittest.TestCase):
    def setUp(self):
        self.agent = os.path.join(util.new_tree("jobs-modal"), "a")
        os.makedirs(self.agent)
        self.states = os.path.join(util.TMP, "modal_states.json")
        fake = os.path.join(util.TMP, "fake_modal_python")
        util.write(fake, "#!%s\nimport json, sys\nst = json.load(open(%r))\nfor i in sys.argv[2:]:\n"
                         "    s = st.get(i, ['unknown', 'not found'])\n"
                         "    print(json.dumps({'id': i, 'state': s[0], 'detail': s[1]}))\n" % (sys.executable, self.states))
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        self.env = mock.patch.dict(os.environ, {"DIRAI_MODAL_PYTHON": fake})
        self.env.start()
        jobs._modal_cache.clear()

    def tearDown(self):
        self.env.stop()

    def set_states(self, st):
        util.write(self.states, json.dumps(st))

    def test_register_poll_and_report(self):
        self.set_states({FC1: ["running", ""], FC2: ["finished", "{'state': 'done'}"]})
        self.assertEqual(jobs.register_modal(self.agent, [FC1, FC2, FC1]), [FC1])   # FC2 is over already
        self.assertEqual([j["id"] for j in jobs.agent_jobs(self.agent, slurm_jobs=[])], [FC1])
        self.set_states({FC1: ["finished", "{'state': 'failed', 'stage': 'court_fit'}"]})
        self.assertEqual([j["id"] for j in jobs.agent_jobs(self.agent, slurm_jobs=[])], [FC1])  # asked < 240 s ago
        self.assertEqual(jobs.agent_jobs(self.agent, slurm_jobs=[], fresh=True), [])
        rep = jobs.report([FC1], self.agent)
        self.assertIn("Modal call  FINISHED", rep)
        self.assertIn("'stage': 'court_fit'", rep)

    def test_no_python_means_no_watch(self):
        with mock.patch.dict(os.environ, {"DIRAI_MODAL_PYTHON": ""}), mock.patch.object(jobs.shutil, "which", lambda n: None):
            self.assertIsNone(jobs.modal_python(self.agent))
            self.assertEqual(jobs.register_modal(self.agent, [FC1]), [])


if __name__ == "__main__":
    unittest.main()
