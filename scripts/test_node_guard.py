#!/usr/bin/env python3
"""A page script that stops early fails, one that ends passes, and one that throws still fails with its own error."""
import subprocess
import unittest

from node_guard import finishing

FORMS = {"arrow": "(async () => {\n%s\n})().catch(e => { console.error(e.message); process.exitCode = 1; });",
         "main": "async function main() {\n%s\n}\nmain().catch(e => { console.error(e.message); process.exitCode = 1; });"}


def run(script):
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=15)


class NodeGuard(unittest.TestCase):
    def test_each_form(self):
        for name, form in FORMS.items():
            with self.subTest(name):
                stuck = form % "  await new Promise(() => {}); throw new Error('never reached');"
                self.assertEqual(run(stuck).returncode, 0, "Node itself still calls this a pass")
                got = run(finishing(stuck))
                self.assertEqual((got.returncode, got.stderr.strip()), (1, "The page script stopped before its end."))
                self.assertEqual(run(finishing(form % "  await Promise.resolve();")).returncode, 0)
                got = run(finishing(form % "  await Promise.resolve(); throw new Error('wrong price');"))
                self.assertEqual((got.returncode, got.stderr.strip()), (1, "wrong price"))

    def test_a_waiting_script_in_another_form_is_refused(self):
        with self.assertRaises(AssertionError):
            finishing("start().then(async () => { await x; });")
        self.assertEqual(finishing("console.log(1)"), "console.log(1)")


if __name__ == "__main__":
    unittest.main()
