"""Make a page script that stops before its end fail its test.

Node leaves with 0 when an awaited promise can never settle, so a page that never started looked like a pass.
"""
import re

#: A script's last top-level call: `(async () => { ... })()` or `main()`.
FORMS = (re.compile(r"^\(async ?\(\) ?=> ?\{.*\}\)\(\)", re.S | re.M), re.compile(r"^main\(\)", re.M))


def finishing(script):
    """The same script, with Node reporting a failure when its main call has not settled at exit."""
    found = [m for form in FORMS for m in form.finditer(script)]
    if not found:
        # Source handed over as a JSON string is not this script's own waiting.
        own = re.sub(r'"(?:[^"\\\n]|\\.)*"', '""', script)
        assert not re.search(r"\bawait\b", own), "a page script that waits needs one top-level (async () => {...})() or main()"
        return script
    assert len(found) == 1, "a page script needs one top-level (async () => {...})() or main()"
    call, = found
    return ('let __ended = false; process.on("exit", (code) => { if (!code && !process.exitCode && !__ended) {'
            ' console.error("The page script stopped before its end."); process.exitCode = 1; } });\n'
            'const __watched = (run) => { run.then(() => { __ended = true; }, () => { __ended = true; }); return run; };\n'
            + script[:call.start()] + "__watched(" + call.group(0) + ")" + script[call.end():])
