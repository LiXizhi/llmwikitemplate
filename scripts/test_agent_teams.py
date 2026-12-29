"""Synthetic round trips in a fresh brain. Never contacts a provider."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class TeamTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "brain"
        subprocess.run([sys.executable, "-B", Path(__file__).with_name("init_brain.py"),
                        "--name", "Demo", "--dest", self.root, "--no-git"],
                       check=True, capture_output=True)
        self.skill = self.root / ".github/skills/agent-teams"
        self.assertEqual(self.cli("list"), [
            {"id": "main", "displayName": "Main", "status": "active"}])
        main = self.cli("recover", "main")
        self.assertTrue(main["role"])
        for field in ("jobs", "rules", "memory", "teamMemory", "handoffs", "localReferences"):
            self.assertFalse(main[field])
        self.assertEqual(self.cli("plan")["jobs"], [])
        self.agents = [{"id": k, "displayName": k.title(), "status": "active", "role": k}
                       for k in ("editor", "researcher")]
        self.save("agents.json", {"version": 1, "agents": self.agents})
        self.home = self.skill / "team/editor"
        self.home.mkdir(parents=True)

    def save(self, path, obj):
        (self.skill / path).write_text(json.dumps(obj), encoding="utf-8")

    def cli(self, *args, data="", fail=False):
        result = subprocess.run([sys.executable, "-B", self.skill / "team.py", *args],
                                cwd=self.root, text=True, input=data, capture_output=True)
        if fail:
            self.assertNotEqual(result.returncode, 0)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

    def test_recovery(self):
        (self.home / "role.md").write_text("Review sources")
        (self.home / "memory.md").write_text("Editor notes")
        (self.skill / "team/shared.md").write_text("Shared conventions")
        for text in ["First", "Second"]:
            self.cli("handoff", "editor", data=text)
        context = self.cli("recover", "editor")
        self.assertEqual(context["role"], "Review sources")
        self.assertEqual(context["memory"], "Editor notes")
        self.assertEqual([x["text"] for x in context["handoffs"]], ["Second", "First"])
        other = self.cli("recover", "researcher")
        self.assertEqual(other["teamMemory"], "Shared conventions")
        self.assertFalse(other["memory"] or other["handoffs"])
        self.cli("recover", "../editor", fail=True)

    def test_rules(self):
        rule = json.loads((self.skill / "rules.example.json").read_text())[0]
        def match(text):
            return self.cli("preview", "editor", "team-bot", "project-room", data=text)["mode"]
        path = self.home / "rules.json"
        self.save(path, [rule])
        self.assertEqual(match("/status"), "ignore")
        rule["enabled"] = True
        self.save(path, [rule])
        self.assertEqual(match("/status today"), "draft")
        self.assertEqual(match("/status2"), "ignore")
        self.save(path, [rule, dict(rule, id="another")])
        self.assertEqual(match("/status"), "ignore")

    def test_reconciliation(self):
        example = (self.skill / "job.example.json").read_text()
        self.cli("new-job", "editor", "morning", data=example)
        self.cli("new-job", "editor", "morning", data=example, fail=True)
        self.assertEqual(self.cli("plan")["jobs"][0]["action"], "disabled")
        path = self.home / "jobs/morning.json"
        self.save(path, dict(json.loads(example), enabled=True))
        job = self.cli("plan")["jobs"][0]
        self.assertEqual(job["action"], "inspect")
        run = ["run", "editor", "morning", "--revision", job["revision"]]
        self.assertEqual(self.cli(*run)["task"], json.loads(example)["task"])
        def action(entries):
            self.save("inventory.local.json", entries)
            return self.cli("plan", "--inventory", self.skill / "inventory.local.json")["jobs"][0]["action"]
        record = dict(job, id="host-1")
        self.assertEqual(action([]), "create")
        self.assertEqual(action([record]), "current")
        self.assertEqual(action([record, record]), "conflict")
        (self.home / "role.md").write_text("New role")
        self.cli(*run, fail=True)
        self.assertEqual(action([record]), "update")
        self.agents[0]["status"] = "paused"
        self.save("agents.json", {"version": 1, "agents": self.agents})
        self.assertEqual(action([record]), "pause")
        self.cli(*run, fail=True)


if __name__ == "__main__":
    unittest.main()
