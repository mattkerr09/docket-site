#!/usr/bin/env python3
"""Check the built robots.txt names each crawler and preserves site-wide rules."""

from pathlib import Path
import re
import unittest

ROBOTS = Path(__file__).resolve().parent.parent / "site" / "robots.txt"
REQUIRED_AGENTS = {
    "*", "Googlebot", "Bingbot", "Applebot", "OAI-SearchBot", "ChatGPT-User",
    "PerplexityBot", "Claude-SearchBot", "Claude-User", "GPTBot", "ClaudeBot",
    "Applebot-Extended", "CCBot",
}


class RobotsGroups(unittest.TestCase):
    def check_robots(self, raw):
        groups = []
        agents, rules = [], []
        sitemaps = []
        for line in raw.splitlines():
            field, _, value = line.split("#", 1)[0].partition(":")
            field, value = field.strip().lower(), value.strip()
            if field == "sitemap":
                sitemaps.append(value)
            elif field == "user-agent":
                if rules:
                    groups.append((agents, rules))
                    agents, rules = [], []
                agents.append(value)
            elif field in ("allow", "disallow"):
                self.assertTrue(agents, f"{field} appears before a user-agent")
                rules.append((field, value))
        if agents:
            groups.append((agents, rules))

        disallows = {}
        seen = set()
        for agents, rules in groups:
            self.assertEqual(len(agents), 1, f"Agents share a group: {agents}")
            agent = agents[0]
            self.assertNotIn(agent.lower(), seen, f"Duplicate user-agent: {agent}")
            seen.add(agent.lower())
            self.assertIn(("allow", "/"), rules, f"No Allow: / for {agent}")
            disallows[agent] = {value for field, value in rules if field == "disallow"}

        missing_agents = REQUIRED_AGENTS - disallows.keys()
        self.assertFalse(missing_agents, f"Missing user-agents: {sorted(missing_agents)}")
        for agent, paths in disallows.items():
            self.assertEqual(paths, disallows["*"], f"Different Disallow rules for {agent}")
        self.assertIn("https://checkengineseo.com/sitemap.xml", sitemaps)
        # Only the tracked Buy and Download hand-off links are closed; no page anyone reads is.
        self.assertEqual(disallows["*"], {"/buy/", "/dl/"})

    def test_built_robots(self):
        self.check_robots(ROBOTS.read_text(encoding="utf-8"))

    def test_missing_bingbot_fails(self):
        raw = ROBOTS.read_text(encoding="utf-8")
        without_bingbot = re.sub(r"User-agent: Bingbot\n(?:(?:Allow|Disallow):[^\n]*\n)+\n", "", raw, count=1)
        self.assertNotEqual(without_bingbot, raw)
        with self.assertRaisesRegex(AssertionError, "Missing user-agents: .*Bingbot"):
            self.check_robots(without_bingbot)


if __name__ == "__main__":
    unittest.main(verbosity=2)
