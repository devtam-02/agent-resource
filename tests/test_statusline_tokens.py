"""statuslines/tokens.js, run by node the way Claude Code runs it: the status JSON on standard input."""
import json
import os
import pathlib
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "statuslines" / "tokens.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def answer(number, tokens_in, tokens_out):
    return {"type": "assistant", "timestamp": f"2027-01-01T00:00:{number:02d}Z",
            "message": {"id": f"m{number}", "usage": {"input_tokens": tokens_in, "output_tokens": tokens_out}}}


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / "home"
    folder.mkdir()
    return folder


@pytest.fixture
def status(tmp_path):
    """The status JSON of a made-up session: two prompts, a subagent in the second."""
    work = tmp_path / "work"
    work.mkdir()
    transcript = tmp_path / "session.jsonl"
    person = {"type": "user", "origin": {"kind": "human"}}
    rows = [{**person, "timestamp": "2027-01-01T00:00:01Z"}, answer(2, 1000, 100),
            {**person, "timestamp": "2027-01-01T00:00:03Z"}, answer(4, 2000, 200)]
    write_rows(transcript, rows)
    write_rows(tmp_path / "session" / "subagents" / "agent-1.jsonl", [answer(5, 4000, 400)])
    return {"session_id": "s1", "transcript_path": str(transcript), "model": {"display_name": "Model"},
            "workspace": {"current_dir": str(work)}, "context_window": {"context_window_size": 200000}}


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    # As Claude Code writes it: no space after a colon.
    path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows), encoding="utf-8")


def run(home, status):
    text = status if isinstance(status, str) else json.dumps(status)
    done = subprocess.run([NODE, str(SCRIPT)], input=text, capture_output=True, encoding="utf-8", timeout=30,
                          env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)})
    assert (done.returncode, done.stderr) == (0, "")
    return re.sub(r"\x1b\[\d+m", "", done.stdout).split("\n")


def cache_folder(home):
    return home / ".claude" / "hooks" / "state"


def test_two_lines_with_the_tokens_of_the_prompt_and_of_the_session(home, status):
    place, tokens = run(home, status)
    assert place.endswith("work")
    assert "ctx in 6k + out 600 (1% full / 200k)" in tokens
    assert "│ in 7k (cache 0) │ out 700" in tokens


def test_the_second_refresh_counts_nothing_twice(home, status):
    assert run(home, status) == run(home, status)


def test_plan_limits_in_the_last_column(home, status):
    status["rate_limits"] = {"five_hour": {"used_percentage": 40}, "seven_day": {"used_percentage": 12}}
    assert run(home, status)[1].endswith("│ 5h 40% · week 12%")


def test_no_plan_limits_no_column(home, status):
    line = run(home, status)[1]
    assert "5h" not in line and "week" not in line


@pytest.mark.parametrize("text", ["", "not json", "{}"])
def test_nothing_on_standard_input_still_gives_two_lines(home, text):
    assert len(run(home, text)) == 2


def test_a_missing_transcript_still_gives_two_lines(home, status):
    status["transcript_path"] += ".gone"
    assert len(run(home, status)) == 2


def test_a_cache_file_older_than_seven_days_is_removed(home, status):
    folder = cache_folder(home)
    folder.mkdir(parents=True)
    old, new, other = (folder / name for name in ("statusline-old.json", "statusline-new.json", "other.json"))
    for path in (old, new, other):
        path.write_text("{}", encoding="utf-8")
    for path, days in ((old, 8), (new, 6), (other, 8)):
        when = time.time() - days * 86400
        os.utime(path, (when, when))
    run(home, status)
    assert sorted(path.name for path in folder.iterdir()) == ["other.json", "statusline-new.json", "statusline-s1.json"]


def test_five_refreshes_at_the_same_time_leave_one_valid_cache(home, status):
    with ThreadPoolExecutor(5) as pool:
        lines = list(pool.map(lambda _: run(home, status)[1], range(5)))
    assert len(set(lines)) == 1
    assert [path.name for path in cache_folder(home).iterdir()] == ["statusline-s1.json"]
    json.loads((cache_folder(home) / "statusline-s1.json").read_text(encoding="utf-8"))


def test_the_cache_is_replaced_not_rewritten_in_place():
    """A reader never sees half a file: the text goes to a file of its own, then takes the name."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "renameSync" in source and "writeFileSync(cf" not in source
