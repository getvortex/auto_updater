import re
import time
from pathlib import Path

DECOMPILE_DIR = Path(__file__).parent / "decompiled"






def save_version(version: str, output: str) -> bool:
    """Save the maketable() output under decompiled/<version>/<timestamp>.lua.
    Skips writing if that exact content was already saved for this version."""
    if not re.fullmatch(r"[\w.-]+", version) or version in {".", ".."}:
        raise ValueError(f"invalid version: {version!r}")

    folder = DECOMPILE_DIR / version
    if folder.exists():
        existing = {f.read_text() for f in folder.glob("*.lua")}
        if output in existing:
            return False

    folder.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    (folder / f"{timestamp}.lua").write_text(output)
    return True


def load_version(version: str) -> str | None:
    """Read back the most recently saved output for a version, if any."""
    folder = DECOMPILE_DIR / version
    files = sorted(folder.glob("*.lua")) if folder.exists() else []
    return files[-1].read_text() if files else None


def eventfolder(text: str):
    m = re.search(r'createEvent\s*\(\s*"(\w{3})"\s*\)', text)
    return m.group(1) if m else None


def functionfolder(text: str):
    m = re.search(r'createFunction\s*\(\s*"(\w{3})"\s*\)', text)
    return m.group(1) if m else None


def getremote(text: str):
    patterns = [
        r'([A-Za-z_]\w*)\s*\["([\w-]+)"\]\s*\(',
        r'([A-Za-z_]\w*)\s*\["([\w-]+)"\]\s*:\s*fire\s*\(',
        r'([A-Za-z_]\w*)\s*\["([\w-]+)"\]\s*:\s*broadcast\s*\(',
    ]

    first = None

    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            if first is None or m.start() < first[0]:
                first = (m.start(), m.group(2))

    return first[1] if first else None


def getconnectremote(text: str):
    m = re.search(
        r'[A-Za-z_]\w*\s*\["([\w-]+)"\]\s*:\s*connect\s*\(',
        text,
    )
    return m.group(1) if m else None


def getsellevent(text: str):
    m = re.search(
        r'u\d+\["([\w-]+)"\]\s*\(\s*v190\s*,\s*v192\s*\)',
        text,
    )
    return m.group(1) if m else None


def getdealershipspawn(text: str):
    m = re.search(
        r'\["label"\]\s*=\s*"Spawn Vehicle".*?u\d+\["([\w-]+)"\]\s*\(\s*u71\.name\s*\)',
        text,
        re.S,
    )
    return m.group(1) if m else None


def getweatherids(text: str):
    m = re.search(r'\.Weather\s*=\s*\{(.*)\}\s*$', text, re.MULTILINE)
    if not m:
        return []
    return re.findall(r'(\w+)\s*=\s*(?:\{elements\b|tbl_\d+\b)', m.group(1))


def getallstrings(text: str):
    return re.findall(
        r'v10\s*\(\s*"StringValue"\s*,\s*"([\w-]+)"',
        text,
    )


def getallremotes(text: str):
    patterns = [
        r'([A-Za-z_]\w*)\s*\["([\w-]+)"\]\s*\(',
        r'([A-Za-z_]\w*)\s*\["([\w-]+)"\]\s*:\s*fire\s*\(',
        r'([A-Za-z_]\w*)\s*\["([\w-]+)"\]\s*:\s*broadcast\s*\(',
        r'([A-Za-z_]\w*)\s*\["([\w-]+)"\]\s*:\s*connect\s*\(',
    ]

    matches = []
    seen = set()

    for pattern in patterns:
        for m in re.finditer(pattern, text):
            remote = m.group(2)
            if remote not in seen:
                seen.add(remote)
                matches.append((m.start(), remote))

    matches.sort(key=lambda x: x[0])
    return [remote for _, remote in matches]


def getallfunctions(text: str):
    aliases = {"ClientFunctions"}

    for match in re.finditer(
        r'([A-Za-z_]\w*)\s*=\s*RuntimeLib\.import\(.*?\.ClientFunctions',
        text,
        re.S,
    ):
        aliases.add(match.group(1))

    patterns = [rf'{re.escape(alias)}\s*\["([\w-]+)"\]\s*\(' for alias in aliases]

    matches = []
    seen = set()

    for pattern in patterns:
        for m in re.finditer(pattern, text):
            function_id = m.group(1)
            if function_id not in seen:
                seen.add(function_id)
                matches.append((m.start(), function_id))

    if not matches and "ClientFunctions" in text:
        for m in re.finditer(r'\["([\w-]+)"\]\s*\(', text):
            function_id = m.group(1)
            if function_id not in seen:
                seen.add(function_id)
                matches.append((m.start(), function_id))

    matches.sort(key=lambda x: x[0])
    return [function_id for _, function_id in matches]


def searchcomponent(text: str):
    for line in text.splitlines():
        m = re.search(r'"identifier",\s*"(\w{3})"', line)
        if m:
            return m.group(1)
    return None


# ----------------------------------------------------------------------
# Lua code generation helpers
# ----------------------------------------------------------------------

eventfoldername = None
functionfoldername = None
def buildremote(eventid: str | None):
    if not eventfoldername or not eventid:
        return "nil"

    return (
        f'game:GetService("ReplicatedStorage")'
        f'["{eventfoldername}"]["{eventid}"]'
    )


def buildfunction(functionid: str | None):
    if not functionfoldername or not functionid:
        return "nil"
    return (
        f'game:GetService("ReplicatedStorage")'
        f'["{functionfoldername}"]["{functionid}"]'
    )

def buildstring(value):
    if value is None:
        return "nil"

    # Match Lua's %q formatting
    escaped = (
        str(value)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )

    return f'"{escaped}"'


def makefield(name, value, is_remote=False, is_function=False):
    if is_remote and is_function:
        raise ValueError("field cannot be both remote and function-backed")

    if is_remote:
        # If it's already a fully-built instance path (e.g. from vconfig.lua's
        # weather path builder), pass it through instead of double-wrapping it
        if isinstance(value, str) and value.startswith("game"):
            return f"    {name} = {value},"

        return f"    {name} = {buildremote(value)},"

    if is_function:
        if isinstance(value, str) and value.startswith("game"):
            return f"    {name} = {value},"

        return f"    {name} = {buildfunction(value)},"

    return f"    {name} = {buildstring(value)},"


def maketable(fields):
    """
    fields = [
        {"name": "...", "value": "...", "remote": True},
        ...
    ]
    """

    lines = ["return {", ""]

    for field in fields:
        lines.append(
            makefield(
                field["name"],
                field["value"],
                field.get("remote", False),
                field.get("function", False),
            )
        )

    lines.append("}")

    return "\n".join(lines)