"""Replay the HTTPS guide's documented filter without making a request."""
from html import unescape
from pathlib import Path
import re
import shlex
import subprocess
import unittest


PAGE = Path(__file__).resolve().parents[1] / "site/how-to/redirect-http-to-https/index.html"


class RedirectExample(unittest.TestCase):
    def test_status_and_destination(self):
        article = PAGE.read_text(encoding="utf-8")
        step = article.split("<h2>First, confirm it rather than assume it</h2>", 1)[1].split("<h2>", 1)[0]
        text = unescape(re.sub(r"<[^>]+>", "", step))
        self.assertNotRegex(text, r"\bhead\s+-1\b")
        url = "http://yourdomain.com/some/deep/page"
        command = next(unescape(code) for code in re.findall(r"<pre><code>(.*?)</code></pre>", step, re.S)
                       if code.startswith("curl -sI "))
        request, pipe, documented_filter = command.partition("|")
        self.assertEqual(shlex.split(request), ["curl", "-sI", url])
        self.assertEqual(pipe, "|")
        args = shlex.split(documented_filter)
        self.assertEqual(args, ["grep", "-Ei", "^(HTTP/|location:)"])
        status = "HTTP/1.1 301 Moved Permanently"
        for header, path in [("Location", "/some/deep/page"), ("location", "/")]:
            with self.subTest(path=path):
                destination = f"{header}: https://yourdomain.com{path}"
                response = subprocess.check_output(
                    ["printf", r"%s\r\nContent-Length: 0\r\n%s\r\n\r\n", status, destination])
                output = subprocess.check_output(args, input=response).decode().splitlines()
                self.assertEqual(output, [status, destination])
        self.assertIn(f"{status}\nLocation: https://yourdomain.com/some/deep/page", text)
        self.assertIn("the path after the domain must be the same in location:", " ".join(text.lower().split()))
        self.assertIn('href="/tools/redirect-checker/"', step)


if __name__ == "__main__":
    unittest.main()
