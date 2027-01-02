#!/usr/bin/env python3
"""PreToolUse hook (Bash, PowerShell): no auto test run without the user, and no secret of one in the conversation.

                                                      main conversation        subagent
- dev-cli --auto-test run ... --yes                -> ask, with the plan       deny
- dev-cli --auto-test secrets ...                  -> deny: the user types it in a terminal of their own
- dev-cli --auto-test export without --no-secrets  -> no opinion               deny
- a command naming the folder of the flows and the history, where secrets are in clear   -> deny

The command is read as the shell reads it: quotes, "&&" chains, $(...), ``bash -c "..."``. It is a guard against
mistakes, not a sandbox: a script that starts dev-cli by itself is not seen.

The decision is printed as hook JSON on stdout; nothing printed means "no opinion".
"""

import json
import os
import re
import shutil
import subprocess
import sys

PLAN_SECONDS = 6                # under the limit of the hook itself (10, hooks.json)
MAX_TEXT = 80                   # of one name or host in the question
MAX_LISTED = 5
MAX_DEPTH = 4                   # of commands inside commands

OPTION = "--auto-test"
#: They read a command out of an argument.
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "eval", "wsl", "cmd", "pwsh", "powershell", "iex", "invoke-expression",
          "start-process", "start", "saps"}
#: What follows them may run more than once.
LOOPS = {"for", "while", "until", "select", "xargs", "parallel", "watch", "foreach", "foreach-object", "%"}
#: They run a script: a run written in it is seen only as text.
SCRIPTS_RE = re.compile(r"(?:python|pypy|py|node|deno|bun|ruby|perl|php|bash|sh|zsh|dash|ksh|source|pwsh|powershell)"
                        r"[\d.]*|[\w-]+\.(?:sh|py|js|rb|pl)")
ALIAS_RE = re.compile(r"\balias\s+([\w.-]+)=")
HEREDOC_RE = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\?([\w.-]+))")
DATA_RE = re.compile(r"\.dev-cli[\\/]+(?:\.[\\/]+)*auto-test(?![\w-])", re.I)
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e\u2066-\u2069]+")


def decision(kind, reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": kind,
                                   "permissionDecisionReason": reason}}


# ---- reading the command -------------------------------------------------------------------------------

class Word:
    """One argument. ``plain``: the shell changes nothing in it. ``spread``: it may become several arguments."""

    def __init__(self):
        self.text, self.plain, self.spread = "", True, False
        self.body = False                               # the text of a heredoc: no argument

    @property
    def option(self):
        """The text as dev-cli reads it: a long dash, as an editor makes of "--", is one."""
        return "--" + self.text[1:].lstrip("-\u2014\u2013") if self.text[:1] in ("\u2014", "\u2013") else self.text

    @property
    def program(self):
        return re.sub(r"\.(?:exe|cmd|bat|ps1)$", "", re.split(r"[\\/]", self.text)[-1].lower())


def _closing(text, start):
    """The index of the ")" that closes the "(" before ``start``."""
    depth = 1
    for index in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[index], 0)
        if depth == 0:
            return index
    return len(text)


def _bodies(text, index, waiting):
    """Give each heredoc in ``waiting`` its text, which starts after the newline at ``index``. Returns the index of
    the last character read. One without an end is no heredoc: nothing is skipped for it."""
    for word, end, tabs in waiting:
        start = r"^\t*" if tabs else "^"
        found = re.compile(start + re.escape(end) + r"\r?$", re.M).search(text, index + 1)
        if found:
            word.text, index = text[index + 1:found.start()], found.end()
    return index


def commands(text, powershell=False, depth=0, lost=None):
    """The simple commands of a command line, each a list of Word; those inside $(...) and ``bash -c`` too. ``lost``
    gets a word when a quote is never closed: what was read then is not what the shell reads."""
    found, words, word, quote, inner, waiting = [], [], None, "", [], []
    escape = "`" if powershell else "\\"
    index = 0

    def end_word():
        nonlocal word
        if word is not None:
            words.append(word)
        word = None

    def end_command():
        nonlocal words
        end_word()
        if words:
            found.append(words)
        words = []

    while index < len(text):
        char, after = text[index], text[index + 1:index + 2]
        if quote == "'":
            if char == "'":
                quote = ""
            else:
                word.text += char
        elif char == escape and after and (not quote or powershell or after in '$`"\\\n'):
            if after != "\n":
                word = word or Word()
                word.text += after
            index += 1
        elif char == "$" and after == "(" or char == "`" and not powershell:
            word = word or Word()
            start = index + (2 if char == "$" else 1)
            stop = _closing(text, start) if char == "$" else text.find("`", start) % (len(text) + 1)
            inner.append(text[start:stop])
            word.text += text[index:stop + 1]
            word.plain, word.spread = False, word.spread or not quote
            index = stop
        elif char == "$" and re.match(r"[\w{?@*]", after):
            word = word or Word()
            word.plain, word.spread = False, word.spread or not quote or after == "@"
            if after == "{":
                stop = text.find("}", index) % (len(text) + 1)
                word.text += text[index:stop + 1]
                word.spread |= text[index:stop + 1].endswith("[@]}")
                index = stop
            else:
                word.text += char
        elif quote:
            if char == quote:
                quote = ""
            else:
                word.text += char
        elif powershell and char == "@" and after in ("'", '"') and (
                here := re.compile(rf"[ \t]*\r?\n(.*?)\r?\n{after}@", re.S).match(text, index + 2)):
            word = word or Word()
            word.text += here[1]
            index = here.end() - 1
        elif char == "<" and not powershell and text[index - 1:index] != "<" and (
                here := HEREDOC_RE.match(text, index)):
            end_word()
            words.append(Word())
            words[-1].body = True
            waiting.append((words[-1], here[2] or here[3] or here[4], here[1]))
            index = here.end() - 1
        elif char in "'\"":
            word, quote = word or Word(), char
        elif char == "#" and word is None:
            index = text.find("\n", index) % (len(text) + 1) - 1
        elif char == "&" and (after == ">" or word is not None and word.text.endswith(">")):
            word = word or Word()
            word.text += char
        elif char in ";|&()\n" or powershell and char in "{}":
            end_command()
            if char == "\n" and waiting:
                index, waiting = _bodies(text, index, waiting), []
        elif char.isspace() or powershell and char == ",":
            end_word()
        else:
            new = word is None
            word = word or Word()
            word.text += char
            if char in "*?[":
                word.plain = False
            elif new and powershell and char == "@":
                word.plain, word.spread = False, True
        index += 1
    end_command()
    if quote and lost is not None:
        lost.append(quote)
    if depth < MAX_DEPTH:
        for command in list(found):
            if any(one.program in SHELLS for one in command):
                inner += [one.text for one in command if re.search(r"\s", one.text)]
        for one in inner:
            found += commands(one, powershell, depth + 1, lost)
    return found


class Call:
    """One ``dev-cli --auto-test <action> ...``."""

    def __init__(self, words, at):
        own, _, action = words[at].option.partition("=")
        rest = _without_redirections(words[at + 1:])
        if action:
            self.action, self.known, spread = action, words[at].plain, False
        else:
            first = rest.pop(0) if rest else Word()
            self.action, self.known, spread = first.text, first.plain, first.spread
        #: Nothing before dev-cli, nor between it and --auto-test, that may point it at other flows.
        self.usual = not any("=" in word.text or word.text.startswith("-") and word.text != "-m" for word in words[:at])
        self.before = {word.program for word in words[:at]}
        self.yes, self.no_secrets = spread, False       # an action only the shell knows may hold all the rest
        self.flow = None
        value = False
        for word in rest:
            text = word.option
            if value:
                value = False
                self.yes |= word.spread
            elif len(text) > 2 and "--yes".startswith(text):
                self.yes = True
            elif len(text) > 2 and "--input".startswith(text):
                value = True
            elif text == "--no-secrets":
                self.no_secrets = True
            elif not text.startswith("-"):
                # An argument only the shell knows may hold "--yes"; quoted, in the place of the flow, it is the flow.
                self.yes |= word.spread or self.flow is not None and not word.plain
                self.flow = self.flow or word

    @property
    def runs(self):
        return self.yes and (self.action == "run" or not self.known)


def _without_redirections(words):
    kept, skip = [], False
    for word in words:
        sign = re.match(r"(?:\d*|&|\*)(?:>>?|<)[&|]?", word.text) if word.plain else None
        if skip:
            skip = False
        elif sign:
            skip = sign.end() == len(word.text)
        elif word.body:
            continue
        else:
            kept.append(word)
    return kept


def _calls(found):
    for words in found:
        for at, word in enumerate(words):
            name = word.option.partition("=")[0]
            if name == OPTION or len(name) > 4 and OPTION.startswith(name) and "dev-cli" in {w.program for w in words}:
                yield Call(words, at)
                break


def _tells_a_run(text):
    """Whether the text holds ``--auto-test``, ``run`` and ``--yes``, in this order."""
    at = text.find(OPTION)
    for wanted in (r"\brun\b", r"--y(?:es?)?\b"):
        found = re.compile(wanted).search(text, at) if at >= 0 else None
        at = found.end() if found else -1
    return at >= 0


def _started(words):
    """The programs a command starts: its own, and the one after ``sudo``, ``env``, ``timeout 60``, ``uv run``..."""
    yield words[0].program
    if words[0].program in ("sudo", "env", "timeout", "time", "nohup", "exec", "command", "uv", "poetry", "nice"):
        yield from (word.program for word in words[1:])


def _hides_a_run(command, found, lost):
    """Whether the command may start a run that is in none of its commands: in a script, in a variable or an alias, or
    after a quote that is never closed."""
    if not _tells_a_run(command):
        return False
    aliases = set(ALIAS_RE.findall(command))
    for words in found:
        words = [word for word in words if not re.match(r"\w+=", word.text)] or words
        first = words[0]
        if first.text in aliases or any(SCRIPTS_RE.fullmatch(name) for name in _started(words)):
            return True
        if first.text[:1] == "$" and not ("=" in first.text or len(words) > 1 and words[1].text == "="):
            return True
        if first.program == "dev-cli" and len(words) > 1 and words[1].spread:
            return True
    return bool(lost)


def _names_data(command, found):
    if DATA_RE.search(re.sub(r"[\"'`]", "", command)):
        return True
    texts = [word.text.replace("\\", "/") for words in found for word in words]
    return (any(re.search(r"(?:^|/)\.dev-cli/*$", text) for text in texts)
            and any(re.match(r"(?:\./)*auto-test(?:/|$)", text) for text in texts))


# ---- the plan, and the question ------------------------------------------------------------------------

def read_plan(flow):
    """What ``run <flow>`` would do, as dev-cli tells it without --yes; None when it cannot be known in time."""
    if not flow or flow[0] in "-\u2014\u2013" or CONTROL_RE.search(flow):
        return None
    exe = shutil.which("dev-cli")
    if exe is None or os.name == "nt" and not exe.lower().endswith(".exe"):       # a .cmd reads its arguments again
        return None
    try:
        done = subprocess.run([exe, OPTION, "run", flow, "--json"], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=PLAN_SECONDS, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        plan = json.loads(done.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return plan if isinstance(plan, dict) and plan.get("schema") == "dev-cli/auto-test-run-plan" else None


def _text(value):
    text = CONTROL_RE.sub(" ", str(value))
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "…"


def _list(values):
    more = len(values) - MAX_LISTED
    return ", ".join(map(_text, values[:MAX_LISTED])) + (f" and {more} more" if more > 0 else "")


def question(plan):
    try:
        calls = int(plan["calls"])
        methods = _list([f"{name} {count}" for name, count in plan["methods"].items()])
        text = (f"Run the auto test flow \"{_text(plan['flow']['name'])}\"? It sends at most "
                f"{calls} call{'s' * (calls != 1)} ({methods}) to {_list(plan['hosts']) or 'no known host'}")
        if int(plan["users"]) > 1:
            text += f", {int(plan['users'])} users at the same time"
        if plan["files"]:
            text += f"; it uploads {_list(plan['files'])}"
        if plan["redirects"]:
            text += "; it follows redirects, which may lead to another host"
        return text + ". Approve only if these hosts are test systems."
    except (AttributeError, KeyError, TypeError, ValueError):
        return ("Run an auto test flow: it sends real requests. There is no plan to show here. Approve only if "
                "you have seen the plan (`dev-cli --auto-test run <flow>` without --yes) and its hosts are "
                "test systems.")


def check(command, agent="", plan=read_plan, powershell=False):
    if "auto-t" not in command and "--au" not in command:
        return None
    lost = []
    found = commands(command, powershell, lost=lost)
    if _names_data(command, found):
        return decision("deny", "This folder holds the secrets of the auto test flows and their history in clear. Use "
                                "`dev-cli --auto-test show` and `history`: they mask the secrets.")
    calls = list(_calls(found))
    if any(call.action == "secrets" for call in calls):
        return decision("deny", "The user types secret values in a terminal of their own, never through Claude Code: "
                                "give them the command `dev-cli --auto-test secrets <flow>` to run there.")
    runs = [call for call in calls if call.runs]
    hidden = not runs and _hides_a_run(command, found, lost)
    if agent:
        if runs or hidden:
            return decision("deny", "A subagent does not run an auto test flow: it sends real requests. Without --yes, "
                                    "`run` shows the plan; the main conversation asks the user.")
        if any(call.action == "export" and not call.no_secrets for call in calls):
            return decision("deny", "A subagent exports a flow only with --no-secrets.")
    if hidden:
        return decision("ask", question(None))
    if not runs:
        return None
    looped = LOOPS & (runs[0].before | {words[0].program for words in found})
    if len(runs) > 1 or looped:
        return decision("deny", "One auto test run per command, outside a loop: the user approves each run with "
                                "its own plan. To repeat a flow, set its rounds.")
    run = runs[0]
    changed = any(call.action == "import" or not call.known for call in calls)
    readable = run.usual and not changed and run.flow is not None and run.flow.plain
    return decision("ask", question(plan(run.flow.text) if readable else None))


def _utf8_stdio():
    """Claude Code talks UTF-8 on stdin / stdout. On Windows the streams default to the console's code page:
    a Vietnamese command then fails to decode, and a hook that fails lets the tool call through."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def main():
    _utf8_stdio()
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    if event.get("tool_name") not in ("Bash", "PowerShell"):
        return 0
    result = check(str((event.get("tool_input") or {}).get("command") or ""),
                   str(event.get("agent_type") or event.get("agent_name") or ""), plan=read_plan,
                   powershell=event["tool_name"] == "PowerShell")
    if result:
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
