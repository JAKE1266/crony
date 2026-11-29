import importlib.metadata as metadata
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from crony import __version__, next_fire, parse

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:
    ZoneInfo = None
    ZoneInfoNotFoundError = Exception

dist = metadata.distribution("crony")
assert dist.version == "1.0.1" == __version__
assert dist.metadata["Requires-Python"] == ">=3.9"
assert dist.metadata.get_all("Requires-Dist") is None
files = {str(item) for item in dist.files or []}
top_levels = {
    name.split("/", 1)[0] for name in files
    if not name.endswith("/")
    and not name.split("/", 1)[0].endswith(".dist-info")
    and not name.startswith("../")
}
assert top_levels == {"crony"}, top_levels
entry_name = next(name for name in files if name.endswith("entry_points.txt"))
entry_points = dist.locate_file(entry_name).read_text(encoding="utf-8")
assert "crony = crony.cli:main" in entry_points

executable_name = "crony.exe" if os.name == "nt" else "crony"
root = Path(sys.executable).parent
candidates = [root / executable_name, root / "Scripts" / executable_name]
executable = next((path for path in candidates if path.is_file()), None)
assert executable is not None, candidates

env = os.environ.copy()
env["PYTHONIOENCODING"] = "cp1252:strict"
env["PYTHONUTF8"] = "0"
env["PYTHONPATH"] = ""


def run(*args, expected=0):
    result = subprocess.run(
        args, env=env, capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode == expected, result.stderr
    return result


assert run(sys.executable, "-m", "crony", "--version").stdout.strip() == "crony 1.0.1"
assert run(str(executable), "--version").stdout.strip() == "crony 1.0.1"
assert "cron 表达式解析" in run(sys.executable, "-m", "crony", "--help").stdout

payload = json.loads(run(
    str(executable), "*/5 * * * *", "--next", "2",
    "--after", "2026-11-21 10:03", "--json",
).stdout)
assert payload["next"] == ["2026-11-21T10:05:00", "2026-11-21T10:10:00"]
assert "周一" in run(
    str(executable), "0 9 * * MON-FRI", "--explain",
).stdout
assert "步长" in run(
    str(executable), "*/0 * * * *", expected=1,
).stderr

assert next_fire(parse("0 0 29 2 *"), after=datetime(2096, 2, 29)) == datetime(2104, 2, 29)
if ZoneInfo is not None:
    try:
        new_york = ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        pass
    else:
        fire = next_fire(parse("30 2 * * *"),
                         after=datetime(2024, 3, 10, 1, 59, tzinfo=new_york))
        assert fire == datetime(2024, 3, 11, 2, 30, tzinfo=new_york)
        assert fire.astimezone(timezone.utc).astimezone(new_york) == fire

print("crony installed smoke: OK")
