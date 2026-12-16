"""Read one offer snapshot per build from the browser's own sale table."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess

SCRIPT = Path(__file__).resolve().parents[1] / "site/sale-bar.js"
SNAPSHOT = """
const api = require(process.argv[1]);
const now = Number(process.argv[2]), bundle = Number(process.argv[3]);
const labels = time => Object.fromEntries(["checkengine", "outlier", "crisp", "bundle"]
  .map(key => [key, api.checkout(time, key, bundle)]));
const list = api.SALES.length ? api.SALES[0].starts - 1 : now;
console.log(JSON.stringify({
  ...api.details(now), labels: labels(now), list: api.APPS.checkengine[1],
  sales: api.SALES,
  variants: [list, ...api.SALES.map(s => s.starts)].map(labels)
}));
"""


def snapshot(moment=None):
    if moment is None:
        clock = os.environ.get("DOCKET_OFFER_NOW")
        moment = datetime.fromisoformat(clock.replace("Z", "+00:00")) if clock else datetime.now(timezone.utc)
    if moment.utcoffset() != timezone.utc.utcoffset(None):
        raise ValueError("DOCKET_OFFER_NOW must be ISO UTC")
    bundle = json.loads((SCRIPT.parents[1] / "data/bundle.json").read_text())
    return json.loads(subprocess.check_output([
        "node", "-e", SNAPSHOT, str(SCRIPT), str(int(moment.timestamp() * 1000)),
        str(round(bundle["standard_price"] * 100)),
    ], text=True))
