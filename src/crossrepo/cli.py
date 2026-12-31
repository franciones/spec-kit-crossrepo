"""crossrepo: changes that span repositories, coordinated from a meta-repository and its workspace of clones.

The meta-repository holds the shared contracts, the registry of services and one small record per change
(changes/<id>/request.md and repos.yaml). Each child repository is cloned once, at workspace/<service>, and keeps
its own specs. Everything else (pending, proposed, released, adopted) is computed from Git.

Exit codes: 0 done, 1 failure, 2 wrong usage, 3 preview shown and nothing written (repeat with --yes).
"""

import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import yaml

__version__ = "0.2.0.dev0"
CONFIG = "crossrepo.yaml"
PREVIEW = 3
DRAFT = "crossrepo-request.md"  # the draft of a request, written inside the feature directory
DEFAULTS = {
    "registry": "registry/services.yaml",  # services.<key>.{repo, provides, consumes}
    "version_file": "platform.yaml",  # top-level "version:" of the meta-repository
    "manifest": "platform.yaml",  # of each child: service, platform.version, provides.<asset>: [paths]
    "workspace": "workspace",
    "changes": "changes",
    "main": "main",
    "remote": "{base}/{repo}.git",  # {repo} of the service; other names are top-level text keys of the registry
    "push_options": [],
    "checks": {"platform": [], "child": []},  # shell commands run from the root; {child} {service} {branch}
    "tests": {},  # <service>: shell command run inside its clone
    "candidate": None,  # {file, marker, variable}: where a child names the ref of the meta-repository it uses
}


class Failure(Exception):
    pass


def git(cwd, *args):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    if result.returncode:
        raise Failure(f"git {' '.join(args)} failed in {cwd}: {result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout.decode("utf-8", "replace").strip()


def git_try(cwd, *args):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    return None if result.returncode else result.stdout.decode("utf-8", "replace").strip()


def read(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def dirty(cwd):
    """Tracked files with uncommitted changes."""
    return git(cwd, "-c", "core.quotepath=off", "diff", "--name-only", "HEAD").splitlines()


class Meta:
    def __init__(self, cwd):
        cwd = Path(cwd).resolve()
        self.root = next((p for p in (cwd, *cwd.parents) if (p / CONFIG).is_file()), None)
        if self.root is None:
            raise Failure(f"no {CONFIG} in this directory or above it: run inside the meta-repository or one of its workspace clones")
        self.cfg = {**DEFAULTS, **(yaml.safe_load(read(self.root / CONFIG)) or {})}
        self.registry = yaml.safe_load(read(self.root / self.cfg["registry"])) or {}
        self.services = self.registry.get("services") or {}
        self.changes_dir = self.cfg["changes"]
        self.here = None
        workspace = self.root / self.cfg["workspace"]
        if cwd != workspace and workspace in cwd.parents:
            name = cwd.relative_to(workspace).parts[0]
            self.here = name if name in self.services else None
        main = self.cfg["main"]
        self.main_ref = f"origin/{main}" if git_try(self.root, "rev-parse", "--verify", "--quiet", f"origin/{main}") else main

    def clone(self, service):
        return self.root / self.cfg["workspace"] / service

    def child_path(self, service):
        return f"{self.cfg['workspace']}/{service}"

    def manifest(self, service, ref=None):
        """The manifest of a child, from its working tree or from a ref of its clone. {} when it cannot be read."""
        clone = self.clone(service)
        try:
            text = git_try(clone, "show", f"{ref}:{self.cfg['manifest']}") if ref else read(clone / self.cfg["manifest"])
            return yaml.safe_load(text or "") or {}
        except (OSError, yaml.YAMLError):
            return {}

    def branch(self, service):
        clone = self.clone(service)
        return (git_try(clone, "branch", "--show-current") or "detached") if (clone / ".git").exists() else None

    def fetch(self):
        if git_try(self.root, "remote", "get-url", "origin") and git_try(self.root, "fetch", "--quiet", "--tags", "origin") is None:
            print("warning: git fetch failed in the meta-repository; using the local state")
        for service in self.services:
            clone = self.clone(service)
            if (clone / ".git").exists() and git_try(clone, "remote", "get-url", "origin") and git_try(clone, "fetch", "--quiet", "origin") is None:
                print(f"warning: git fetch failed in {self.child_path(service)}; using the local state")

    def changes(self):
        """{id: ref}. The local branch named after the change wins, then origin/<id>, then main."""
        found = {}
        refs = git(self.root, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes/origin").splitlines()
        for ref in [self.main_ref, *refs]:
            listed = git_try(self.root, "ls-tree", "-d", "--name-only", ref, f"{self.changes_dir}/") or ""
            for name in (line.rsplit("/", 1)[-1] for line in listed.splitlines()):
                current = found.get(name)
                rank = [name, f"origin/{name}", self.main_ref].index(ref) if ref in (name, f"origin/{name}", self.main_ref) else 3
                if current is None or rank < current[0]:
                    found[name] = (rank, ref)
        return {name: ref for name, (_, ref) in sorted(found.items())}

    def resolve(self, wanted):
        known = self.changes()
        if not wanted:
            wanted = git_try(self.root, "branch", "--show-current") or ""
            if wanted not in known:
                raise Failure("name the change: " + (", ".join(known) or "none recorded"))
        matches = [name for name in known if name == wanted or name.startswith(wanted.rstrip("-") + "-")]
        if len(matches) != 1:
            raise Failure(f"'{wanted}' does not name one change. Recorded: " + (", ".join(known) or "none"))
        return matches[0], known[matches[0]]

    def show(self, ref, path):
        return git_try(self.root, "show", f"{ref}:{path}")

    def release_of(self, change):
        """The lowest released version that contains the change, from the tags. None when no release does."""
        names = git(self.root, "for-each-ref", "--format=%(refname:lstrip=2)", "refs/tags/v*").splitlines()
        versions = sorted((name[1:] for name in names if version_key(name[1:]) is not None), key=version_key)
        if not versions:
            return None
        wanted = "".join(f"refs/tags/v{version}:{self.changes_dir}/{change}/repos.yaml\n" for version in versions)
        result = subprocess.run(["git", "cat-file", "--batch-check"], cwd=self.root, input=wanted.encode("utf-8"), capture_output=True)
        found = result.stdout.decode("utf-8", "replace").splitlines()  # one line per version, in the same order
        if result.returncode or len(found) != len(versions):
            raise Failure(f"could not read the tags of the meta-repository: {result.stderr.decode('utf-8', 'replace').strip()}")
        return next((version for version, line in zip(versions, found) if not line.endswith(" missing")), None)

    def switch(self, change):
        """Puts the working tree of the meta-repository on the branch of the change."""
        if git_try(self.root, "branch", "--show-current") == change:
            return
        changed = dirty(self.root)
        if changed:
            raise Failure(f"the meta-repository has uncommitted changes ({', '.join(changed[:3])}); not switching its branch")
        if git_try(self.root, "rev-parse", "--verify", "--quiet", f"refs/heads/{change}"):
            git(self.root, "switch", "--quiet", change)
        elif git_try(self.root, "rev-parse", "--verify", "--quiet", f"origin/{change}"):
            git(self.root, "switch", "--quiet", "-c", change, "--track", f"origin/{change}")
        else:
            raise Failure(f"branch {change} does not exist in this clone of the meta-repository")


# --- the state of a change, computed --------------------------------------------------------------------------------


def version_of(text):
    match = re.search(r"^version:\s*[\"']?([^\s\"'#]+)", text or "", re.MULTILINE)
    return match.group(1) if match else None


def version_key(text):
    """The numeric parts of a version, to compare it with others. None when it is not numeric: it compares with nothing."""
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)+", text or ""):
        return None
    parts = [int(part) for part in text.split(".")]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def load_state(meta, change, ref):
    base = f"{meta.changes_dir}/{change}"
    data = yaml.safe_load(meta.show(ref, f"{base}/repos.yaml") or "") or {}
    request = data.get("request") or {}
    state = {
        "id": change,
        "ref": ref,
        "title": (meta.show(ref, f"{base}/request.md") or "# ?").splitlines()[0].lstrip("# ").strip(),
        "origin": request.get("from"),
        "needs": request.get("needs") or {},
        "repos": {name: (entry or {}).get("branch") for name, entry in (data.get("repos") or {}).items()},
    }
    state["merged"] = meta.show(meta.main_ref, f"{base}/repos.yaml") is not None
    source = meta.main_ref if state["merged"] else ref
    release = meta.release_of(change) if state["merged"] else None
    state["released"] = release is not None
    state["version"] = release or version_of(meta.show(source, meta.cfg["version_file"]))
    state["bumped"] = state["version"] != version_of(meta.show(meta.main_ref, meta.cfg["version_file"])) or state["merged"]
    state["pending"] = [name for name in state["needs"] if name not in state["repos"]]
    assets = [asset for wanted in state["needs"].values() for asset in wanted]
    state["missing"] = [
        asset
        for asset in assets
        if not state["merged"] and subprocess.run(["git", "diff", "--quiet", meta.main_ref, ref, "--", asset], cwd=meta.root).returncode == 0
    ]
    state["sent"] = git_try(meta.root, "rev-parse", f"origin/{change}") == git_try(meta.root, "rev-parse", ref) or state["merged"]
    state["children"] = {}
    for name, branch in state["repos"].items():
        clone = meta.clone(name)
        info = {"branch": branch, "current": meta.branch(name), "declared": None, "adopted": False}
        if info["current"]:
            info["declared"] = str((meta.manifest(name).get("platform") or {}).get("version"))
            main = meta.cfg["main"]
            child_main = f"origin/{main}" if git_try(clone, "rev-parse", "--verify", "--quiet", f"origin/{main}") else main
            on_main = version_key(str((meta.manifest(name, child_main).get("platform") or {}).get("version")))
            info["adopted"] = state["released"] and on_main is not None and on_main >= version_key(state["version"])
        state["children"][name] = info
    state["integrated"] = state["released"] and not state["pending"] and all(c["adopted"] for c in state["children"].values())
    return state


def stage(state):
    """(stage, next step) of a change."""
    waiting = [name for name, child in state["children"].items() if not child["adopted"]]
    if state["integrated"]:
        return "integrated", "nothing to do"
    if state["released"]:
        return f"released v{state['version']}", f"waiting for {', '.join(waiting)}: ship pins the version where it is not pinned yet; then merge the PR/MR of each one"
    if state["merged"]:
        return "merged, not tagged", "ship (creates the tag and pins the version in the children)"
    if state["pending"]:
        names = ", ".join(state["pending"])
        hint = "" if state["sent"] else "; ship sends the request when someone else owns that repository"
        return f"pending on {names}", f"{names}: do its part in its workspace clone, then sync{hint}"
    if state["missing"]:
        return "in progress", f"sync ({', '.join(state['missing'])} not brought from the provider yet)"
    if state["sent"]:
        return "sent", "merge the PR/MR of the meta-repository, then ship again"
    return "contract proposed", "finish the implementations, then ship"


def stale_clones(meta, states):
    """Clones (and the meta-repository) left on a branch whose commits are all in main already."""
    main, notes = meta.cfg["main"], []
    integrated = {(name, branch): state["id"] for state in states if state["integrated"] for name, branch in state["repos"].items()}
    integrated.update({(None, state["id"]): state["id"] for state in states if state["merged"]})
    places = [(None, meta.root, "meta-repository")] + [(name, meta.clone(name), meta.child_path(name)) for name in meta.services]
    for name, path, label in places:
        if not (path / ".git").exists():
            continue
        branch = git_try(path, "branch", "--show-current")
        target = f"origin/{main}" if git_try(path, "rev-parse", "--verify", "--quiet", f"origin/{main}") else main
        if not branch or branch == main or git_try(path, "rev-parse", "HEAD") == git_try(path, "rev-parse", target):
            continue
        change = integrated.get((name, branch))
        if change or git_try(path, "merge-base", "--is-ancestor", "HEAD", target) is not None:
            why = f"of change {change}, already integrated" if change else f"whose commits are all in {main} already"
            notes.append(f"{label}: is on branch {branch}, {why}. Before the next feature: git switch {main} and git pull")
    return notes


def print_state(meta, state):
    name, step = stage(state)
    print(f"{state['id']}  [{name}]  {state['title']}")
    wanted = "; ".join(f"{service}: {', '.join(assets)}" for service, assets in state["needs"].items())
    print(f"  requested by {state['origin']} from {wanted}")
    for service in state["pending"]:
        print(f"  - {service}: pending (no branch in this change yet)")
    for service, child in state["children"].items():
        if child["current"] is None:
            where = "no clone in the workspace"
        else:
            other = "" if child["current"] == child["branch"] else f" (the clone is on {child['current']})"
            where = f"declares {child['declared']}{other}"
        print(f"  - {service}: branch {child['branch']}, {where}{', adopted' if child['adopted'] else ''}")
    print(f"  next step: {step}")


# --- text edits that keep comments and line endings ----------------------------------------------------------------


def set_version(text, version, indented):
    pattern = r"^(\s+version:\s*)([\"']?)[^\s\"'#]+([\"']?)" if indented else r"^(version:\s*)([\"']?)[^\s\"'#]+([\"']?)"
    return re.sub(pattern, lambda m: f"{m.group(1)}{m.group(2)}{version}{m.group(3)}", text, count=1, flags=re.MULTILINE)


def set_ref(text, rule, ref, candidate):
    """Points the child at a ref of the meta-repository: the 'ref:' after the marker, and the candidate variable."""
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    marker = next((i for i, line in enumerate(lines) if rule.get("marker", "") in line), None) if rule.get("marker") else 0
    if marker is not None:
        for i in range(marker, len(lines)):
            if re.match(r"\s*ref:\s*\S", lines[i]):
                lines[i] = re.sub(r"(ref:\s*)\S+", lambda m: m.group(1) + ref, lines[i], count=1)
                break
    variable = rule.get("variable")
    if variable:
        lines = [line for line in lines if not re.match(rf"\s*{re.escape(variable)}:", line)]
        if candidate:
            entry = f'  {variable}: "{ref}"'
            block = next((i for i, line in enumerate(lines) if re.match(r"variables:\s*$", line)), None)
            if block is None:
                lines += ["variables:", entry, ""] if lines and lines[-1] == "" else ["", "variables:", entry]
            else:
                lines.insert(block + 1, entry)
    return eol.join(lines)


def aligned(meta, service, version, ref, candidate):
    """{relative path: text} of the files of a child once it points at the ref. Only files that would change."""
    clone, result = meta.clone(service), {}
    wanted = {meta.cfg["manifest"]: lambda text: set_version(text, version, indented=True)}
    rule = meta.cfg["candidate"]
    if rule:
        wanted[rule["file"]] = lambda text: set_ref(text, rule, ref, candidate)
    for path, edit in wanted.items():
        if (clone / path).is_file():
            before = read(clone / path)
            after = edit(before)
            if after != before:
                result[path] = after
    return result


def align_files(meta):
    return {meta.cfg["manifest"], *([meta.cfg["candidate"]["file"]] if meta.cfg["candidate"] else [])}


def run_checks(meta, change, services, tests=True):
    """Runs the configured commands. Returns the list of failures."""
    jobs = [(command, meta.root, "meta-repository") for command in meta.cfg["checks"].get("platform") or []]
    for service in services:
        values = {"child": meta.child_path(service), "service": service, "branch": change}
        jobs += [(command.format(**values), meta.root, service) for command in meta.cfg["checks"].get("child") or []]
        if tests and meta.cfg["tests"].get(service):
            jobs.append((meta.cfg["tests"][service], meta.clone(service), f"{service} (tests)"))
    failures = []
    for command, cwd, label in jobs:
        result = subprocess.run(command, cwd=cwd, shell=True, capture_output=True)
        ok = result.returncode == 0
        print(f"  {'OK  ' if ok else 'FAIL'}  {label}: {command}")
        if not ok:
            failures.append(label)
            output = (result.stdout + result.stderr).decode("utf-8", "replace").strip().splitlines()
            print("\n".join(f"        {line}" for line in output[-15:]))
    return failures


# --- commands -----------------------------------------------------------------------------------------------------


def clone_url(meta, service):
    names = {key: value for key, value in meta.registry.items() if isinstance(value, str)}
    return meta.cfg["remote"].format(repo=meta.services[service]["repo"], **names)


def open_clone(meta, service):
    target = meta.clone(service)
    if target.exists():
        print(f"{service}: already at {meta.child_path(service)} (branch {meta.branch(service)})")
        return True
    target.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["git", "clone", "--quiet", clone_url(meta, service), str(target)], capture_output=True)
    if result.returncode:
        print(f"{service}: could not clone: {result.stderr.decode('utf-8', 'replace').strip()}")
        return False
    print(f"{service}: cloned at {meta.child_path(service)} (branch {meta.branch(service)})")
    return True


def cmd_open(meta, args):
    unknown = [name for name in args.services if name not in meta.services]
    if unknown:
        raise Failure(f"not in the registry: {', '.join(unknown)}. Services: {', '.join(meta.services)}")
    return 0 if all([open_clone(meta, name) for name in args.services]) else 1


def other_services(meta, service):
    return {name: entry for name, entry in meta.services.items() if name != service}


def cmd_detect(meta, args):
    """Signals that the current feature of a child depends on another repository. Reads only."""
    service = require_child(meta)
    clone = meta.clone(service)
    spec = Path(args.spec) if args.spec else clone / "specs" / (meta.branch(service) or "")
    spec = spec if spec.is_absolute() else clone / spec
    if not spec.is_dir():
        raise Failure(f"feature directory not found ({spec}); name it with --spec")
    consumes = set(meta.services[service].get("consumes") or [])
    files = [p for p in sorted(spec.rglob("*")) if p.is_file() and p.suffix.lower() in (".md", ".yaml", ".yml", ".json")]
    files = [p for p in files if p.name != DRAFT]
    print(f"Feature: {spec.relative_to(clone).as_posix()} ({len(files)} file(s)) of service {service}")
    found = False
    for name, entry in other_services(meta, service).items():
        terms = [name, entry.get("repo", "").rsplit("/", 1)[-1], *(entry.get("provides") or [])]
        pattern = re.compile("|".join(rf"(?<![\w-]){re.escape(t)}(?![\w-])" for t in terms if len(t) > 2), re.IGNORECASE)
        hits = [
            f"{path.relative_to(clone).as_posix()}:{number}"
            for path in files
            for number, line in enumerate(read(path).splitlines(), 1)
            if pattern.search(line)
        ]
        if not hits:
            continue
        found = True
        print(f"\n{name}: {len(hits)} mention(s), for example {', '.join(hits[:3])}")
        for asset in entry.get("provides") or []:
            if not asset.startswith("contracts/"):
                continue
            published = git_try(meta.root, "cat-file", "-e", f"{meta.main_ref}:{asset}") is not None
            role = "this service consumes it" if asset in consumes else "this service does NOT consume it in the registry"
            print(f"  {asset}: {'published' if published else 'NOT PUBLISHED YET'} in the meta-repository; {role}")
    open_changes = [s for s in (load_state(meta, c, r) for c, r in meta.changes().items()) if not s["integrated"]]
    mine = [s for s in open_changes if service == s["origin"] or service in s["needs"]]
    if mine:
        print("\nOpen changes that involve this service:")
        for state in mine:
            print(f"  {state['id']} [{stage(state)[0]}] {state['title']}")
    if not found:
        print("\nNo mention of another service of the registry.")
    print("\nThese are signals, not conclusions: compare what the feature needs with the published contract before requesting.")
    return 0


def require_child(meta):
    if not meta.here:
        raise Failure(f"run this command inside {meta.cfg['workspace']}/<service>, in the clone of the repository that has the need")
    return meta.here


def slug(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:40].rstrip("-")


def cmd_request(meta, args):
    origin = require_child(meta)
    target = args.to
    if target not in meta.services or target == origin:
        raise Failure(f"--to must be another service of the registry: {', '.join(other_services(meta, origin))}")
    provided = meta.services[target].get("provides") or []
    shared = [a for a in provided if a in (meta.services[origin].get("consumes") or []) and a.startswith("contracts/")]
    assets = args.asset or shared
    if not assets:
        raise Failure(f"{origin} consumes no contract of {target} in the registry; name one with --asset")
    wrong = [asset for asset in assets if asset not in provided]
    if wrong:
        raise Failure(f"{target} does not provide {', '.join(wrong)}. It provides: {', '.join(provided)}")
    branch = meta.branch(origin)
    if branch in (meta.cfg["main"], "detached"):
        raise Failure(f"the clone of {origin} is on '{branch}': a request is born on the branch of the feature")
    body = read(args.draft).strip() if args.draft else ""
    if len(body) < 40:
        raise Failure("the draft (--draft) must say what is needed and how to tell it is met")
    numbers = [int(name[:3]) for name in meta.changes() if re.match(r"\d{3}-", name)]
    change = f"{max(numbers, default=0) + 1:03d}-{slug(args.title)}"
    request = f"# {args.title}\n\n- From: {origin} (branch `{branch}`)\n- To: {target} ({', '.join(assets)})\n\n{body}\n"
    repos = yaml.safe_dump(
        {"request": {"from": origin, "needs": {target: assets}}, "repos": {origin: {"branch": branch}}}, sort_keys=False, allow_unicode=True
    )
    base = f"{meta.changes_dir}/{change}"
    print(f"Change {change}, on the new branch '{change}' of the meta-repository (from {meta.main_ref}). Nothing is pushed.\n")
    print(f"--- {base}/request.md\n{request}\n--- {base}/repos.yaml\n{repos}")
    if not args.yes:
        print("Nothing was written. Repeat with --yes after approval.")
        return PREVIEW
    changed = dirty(meta.root)
    if changed:
        raise Failure(f"the meta-repository has uncommitted changes ({', '.join(changed[:3])}); not switching its branch")
    git(meta.root, "switch", "--quiet", "--no-track", "-c", change, meta.main_ref)
    write(meta.root / base / "request.md", request)
    write(meta.root / base / "repos.yaml", repos)
    git(meta.root, "add", base)
    git(meta.root, "commit", "--quiet", "-m", f"feat(changes): request {change} ({origin} -> {target})")
    print(f"Recorded: commit {git(meta.root, 'rev-parse', '--short', 'HEAD')} on branch {change} of the meta-repository.")
    open_clone(meta, target)
    print(f"Next step: {target} does its part in {meta.child_path(target)}; then 'sync {change[:3]}' at the root of the meta-repository.")
    return 0


def cmd_status(meta, args):
    if not args.offline:
        meta.fetch()
    known = meta.changes()
    if args.change:
        known = dict([meta.resolve(args.change)])
    states = [load_state(meta, change, ref) for change, ref in known.items()]
    shown = states if args.change or args.all else [state for state in states if not state["integrated"]]
    if not shown:
        print("No open cross-repo change." if states else "No cross-repo change recorded.")
    for state in shown:
        print_state(meta, state)
        print()
    for note in stale_clones(meta, states):
        print(f"warning: {note}")
    if meta.here:
        owed = [s["id"] for s in shown if meta.here in s["pending"]]
        print(f"You are in {meta.here}." + (f" Pending on you: {', '.join(owed)}." if owed else ""))
    return 0


def contract_files(meta, service, asset):
    """[(source path in the clone, destination path in the meta-repo)] of a contract the service provides."""
    declared = (meta.manifest(service).get("provides") or {}).get(asset) or []
    sources = [meta.clone(service) / path for path in declared]
    sources = [path for path in sources if path.is_file()]
    existing = [p for p in sorted((meta.root / asset).glob("*")) if p.is_file() and p.suffix.lower() in (".yaml", ".yml", ".json")]
    pairs = []
    for source in sources:
        if len(sources) == 1 and len(existing) == 1:
            name = existing[0].name
        elif len(sources) == 1 and re.search(r"^[\"']?openapi[\"']?\s*:", read(source), re.MULTILINE):
            name = f"openapi{source.suffix}"
        else:
            name = source.name
        pairs.append((source, f"{asset}/{name}"))
    return pairs


def bump_minor(version):
    parts = version.split(".")
    return f"{parts[0]}.{int(parts[1]) + 1}.0"


def cmd_sync(meta, args):
    require_root(meta)
    change, ref = meta.resolve(args.change)
    state = load_state(meta, change, ref)
    if state["merged"]:
        raise Failure(f"{change} is in {meta.cfg['main']} already: use ship")
    repos, copies, notes = dict(state["repos"]), [], []
    for service, assets in state["needs"].items():
        current = meta.branch(service)
        if current is None:
            notes.append(f"{service}: no clone at {meta.child_path(service)} (open {service})")
            continue
        if current in (meta.cfg["main"], "detached"):
            notes.append(f"{service}: the clone is on '{current}'; its part has not started")
            continue
        repos[service] = current
        for asset in assets:
            pairs = contract_files(meta, service, asset)
            if not pairs:
                notes.append(f"{service}: the manifest declares no file for {asset} under 'provides'")
            copies += [(service, source, target) for source, target in pairs]
    main_version = version_of(meta.show(meta.main_ref, meta.cfg["version_file"]))
    version = args.version or (state["version"] if state["version"] != main_version else bump_minor(main_version))
    if version_key(version) is None:
        raise Failure(f"version '{version}' is not numeric (expected e.g. 1.2.0)")
    edits = {service: aligned(meta, service, version, change, candidate=True) for service in repos if meta.branch(service)}

    print(f"Change {change}: candidate version {version} ({meta.cfg['main']} is at {main_version})")
    for service, source, target in copies:
        same = (meta.root / target).is_file() and (meta.root / target).read_bytes() == source.read_bytes()
        print(f"  contract  {meta.child_path(service)}/{source.relative_to(meta.clone(service)).as_posix()} -> {target}{' (same)' if same else ''}")
    for service, branch in repos.items():
        print(f"  repo      {service}: branch {branch}{'' if service in state['repos'] else ' (joins this change)'}")
    for service, files in edits.items():
        for path in files:
            print(f"  candidate {meta.child_path(service)}/{path}: will point at {change} / {version} (not committed)")
    for note in notes:
        print(f"  warning   {note}")
    if not args.yes:
        print("Nothing was written. Repeat with --yes after approval.")
        return PREVIEW

    meta.switch(change)
    for _, source, target in copies:
        (meta.root / target).parent.mkdir(parents=True, exist_ok=True)
        (meta.root / target).write_bytes(source.read_bytes())
    version_path = meta.root / meta.cfg["version_file"]
    write(version_path, set_version(read(version_path), version, indented=False))
    data = yaml.safe_load(read(meta.root / meta.changes_dir / change / "repos.yaml"))
    data["repos"] = {service: {"branch": branch} for service, branch in repos.items()}
    write(meta.root / meta.changes_dir / change / "repos.yaml", yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    git(meta.root, "add", meta.cfg["version_file"], f"{meta.changes_dir}/{change}", *sorted({target for _, _, target in copies}))
    if git_try(meta.root, "diff", "--cached", "--quiet") is None:
        git(meta.root, "commit", "--quiet", "-m", f"feat(changes): sync {change}")
        print(f"Recorded: commit {git(meta.root, 'rev-parse', '--short', 'HEAD')} on branch {change} of the meta-repository.")
    else:
        print("The meta-repository was in sync already.")
    for service, files in edits.items():
        for path, text in files.items():
            write(meta.clone(service) / path, text)
    present = [service for service in repos if meta.branch(service)]
    print("Checks against the local candidate version:")
    failures = run_checks(meta, change, present, tests=False)
    for service in present:
        wanted = (meta.manifest(service).get("platform") or {}).get("files") or []
        missing = [target for owner, _, target in copies if owner != service and target not in wanted]
        if missing and any(a in (meta.services[service].get("consumes") or []) for a in (t.rsplit("/", 1)[0] for t in missing)):
            print(f"  warning: {service} does not list {', '.join(missing)} in platform.files, so it does not receive the file")
    return 1 if failures else 0


def require_root(meta):
    if meta.here:
        raise Failure(f"run this command at the root of the meta-repository ({meta.root}), not inside a clone")


def ahead(cwd, branch):
    """Commits of the branch that origin does not have. None when origin does not have the branch."""
    if git_try(cwd, "rev-parse", "--verify", "--quiet", f"origin/{branch}") is None:
        return None
    return int(git(cwd, "rev-list", "--count", f"origin/{branch}..{branch}"))


def push(meta, cwd, *what):
    options = [part for option in meta.cfg["push_options"] for part in ("-o", option)] if what[0] != "--tag" else []
    target = what[1:] if what[0] == "--tag" else ("-u", "origin", *what)
    git(cwd, "push", "--quiet", *options, *(("origin", *target) if what[0] == "--tag" else target))


def cmd_ship(meta, args):
    require_root(meta)
    if not args.offline:
        meta.fetch()
    change, ref = meta.resolve(args.change)
    state = load_state(meta, change, ref)
    if state["integrated"]:
        print(f"{change} is integrated already.")
        return 0
    remote = git_try(meta.root, "remote", "get-url", "origin")
    if not state["merged"]:
        meta.switch(change)
        changed = dirty(meta.root)
        if changed:
            raise Failure(f"the meta-repository has uncommitted changes: {', '.join(changed[:5])}")
        if state["pending"] or state["missing"]:
            reason = f"pending on {', '.join(state['pending'])}" if state["pending"] else f"without {', '.join(state['missing'])}"
            if ahead(meta.root, change) == 0:
                print(f"{change}: request sent already; {reason}. After the provider's part: sync.")
                return 0
            print(f"{change} cannot be shipped whole yet ({reason}).")
            print(f"Only the request can be sent: push of branch {change} of the meta-repository to {remote}")
            if not args.yes:
                print("Nothing was pushed. Repeat with --yes after approval.")
                return PREVIEW
            push(meta, meta.root, change)
            print("Request sent.")
            return 0
        return ship_candidate(meta, args, state, remote)
    return ship_release(meta, args, state, remote)


def ship_candidate(meta, args, state, remote):
    change, problems, plan = state["id"], [], []
    for service, child in state["children"].items():
        clone = meta.clone(service)
        if child["current"] != child["branch"]:
            problems.append(f"{service}: the clone is on '{child['current']}', the change records '{child['branch']}'")
            continue
        if aligned(meta, service, state["version"], change, candidate=True):
            problems.append(f"{service}: does not point at the candidate version yet; run sync")
        loose = [path for path in dirty(clone) if path not in align_files(meta)]
        if loose:
            problems.append(f"{service}: uncommitted changes: {', '.join(loose[:5])}")
        plan.append((service, clone, child["branch"]))
    if not state["bumped"]:
        problems.append("the version of the meta-repository is the one of main; run sync")
    if problems:
        print("Cannot ship:\n" + "\n".join(f"  - {problem}" for problem in problems))
        return 1
    print(f"Checks of {change} (candidate version {state['version']}):")
    failures = run_checks(meta, change, [service for service, _, _ in plan], tests=not args.no_tests)
    if args.no_tests and meta.cfg["tests"]:
        print("  NOT RUN  tests of the repositories (--no-tests)")
    if failures:
        print(f"Not shipping: failed {', '.join(failures)}.")
        return 1
    print("\nWhat will be pushed:")
    kind = "PR/MR, " if meta.cfg["push_options"] else ""
    print(f"  meta-repository: branch {change} -> {remote}{' (PR/MR)' if kind else ''}")
    for service, clone, branch in plan:
        pending = [path for path in dirty(clone) if path in align_files(meta)]
        extra = f", with a new commit of {', '.join(pending)}" if pending else ""
        print(f"  {service}: branch {branch} -> {git_try(clone, 'remote', 'get-url', 'origin')} ({kind}candidate version{extra})")
    if not args.yes:
        print("Nothing was pushed. Repeat with --yes after approval.")
        return PREVIEW
    push(meta, meta.root, change)
    for service, clone, branch in plan:
        pending = [path for path in dirty(clone) if path in align_files(meta)]
        if pending:
            git(clone, "add", *pending)
            git(clone, "commit", "--quiet", "-m", f"chore(platform): use candidate {change}")
        push(meta, clone, branch)
    print(f"Pushed. Next step: merge the PR/MR of the meta-repository; then 'ship {change[:3]}' again.")
    return 0


def ship_release(meta, args, state, remote):
    change, version = state["id"], state["version"]
    tag = f"v{version}"
    need_tag = not state["released"]
    plan, notes = [], []
    for service, child in state["children"].items():
        if child["adopted"]:
            continue
        clone = meta.clone(service)
        if child["current"] != child["branch"]:
            notes.append(f"{service}: the clone is on '{child['current']}', not on '{child['branch']}'; left untouched")
            continue
        declared, pinned = version_key(child["declared"]), version_key(version)
        if declared is not None and pinned is not None and declared > pinned:
            notes.append(f"{service}: its branch declares {child['declared']}, later than {version}; left untouched")
            continue
        loose = [path for path in dirty(clone) if path not in align_files(meta)]
        if loose:
            notes.append(f"{service}: uncommitted changes ({', '.join(loose[:3])}); left untouched")
            continue
        edits = aligned(meta, service, version, tag, candidate=False)
        unsent = ahead(clone, child["branch"])
        if edits or dirty(clone) or unsent is None or unsent > 0:
            plan.append((service, clone, child["branch"], edits))
        else:
            notes.append(f"{service}: version {version} pushed already; its PR/MR still has to be merged")
    if need_tag:
        print(f"  tag {tag} on {meta.main_ref} ({git(meta.root, 'rev-parse', '--short', meta.main_ref)}) -> {remote}")
    for service, clone, branch, edits in plan:
        files = f" ({', '.join(edits)})" if edits else ""
        print(f"  {service}: pins version {version}{files}, commit and push of branch {branch} -> {git_try(clone, 'remote', 'get-url', 'origin')}")
    for note in notes:
        print(f"  warning: {note}")
    if not need_tag and not plan:
        print(f"{change}: nothing to push now.")
        return 0
    if not args.yes:
        print("Nothing was pushed. Repeat with --yes after approval.")
        return PREVIEW
    if need_tag:
        git(meta.root, "tag", tag, meta.main_ref)
        push(meta, meta.root, "--tag", tag)
    for service, clone, branch, edits in plan:
        for path, text in edits.items():
            write(clone / path, text)
        pending = [path for path in dirty(clone) if path in align_files(meta)]
        if pending:
            git(clone, "add", *pending)
            git(clone, "commit", "--quiet", "-m", f"chore(platform): adopt {tag}")
        push(meta, clone, branch)
    print(f"Done. Next step: merge the PR/MR of each child; 'status {change[:3]}' shows when it is integrated.")
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="crossrepo", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"crossrepo {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    sub = commands.add_parser("open", help="meta-repo: clone child repositories into the workspace")
    sub.add_argument("services", nargs="+")
    sub = commands.add_parser("detect", help="child: signals that the current feature depends on another repository")
    sub.add_argument("--spec", help="feature directory (default: specs/<current branch>)")
    sub = commands.add_parser("request", help="child: record what this repository needs from another one")
    sub.add_argument("--to", required=True)
    sub.add_argument("--title", required=True)
    sub.add_argument("--draft", required=True, help="file with the need and how to tell it is met")
    sub.add_argument("--asset", action="append", help="contract of the target (default: the ones this service consumes)")
    sub.add_argument("--yes", action="store_true")
    sub = commands.add_parser("status", help="anywhere: the open changes and the next step of each")
    sub.add_argument("change", nargs="?")
    sub.add_argument("--all", action="store_true", help="include the integrated ones")
    sub.add_argument("--offline", action="store_true")
    sub = commands.add_parser("sync", help="meta-repo: bring the contract from the provider and hand it to the others")
    sub.add_argument("change", nargs="?")
    sub.add_argument("--version", help="version this change will be released as (default: next minor)")
    sub.add_argument("--yes", action="store_true")
    sub = commands.add_parser("ship", help="meta-repo: check and push, then tag and pin the released version")
    sub.add_argument("change", nargs="?")
    sub.add_argument("--no-tests", action="store_true")
    sub.add_argument("--offline", action="store_true")
    sub.add_argument("--yes", action="store_true")

    args = parser.parse_args(argv)
    handlers = {"open": cmd_open, "detect": cmd_detect, "request": cmd_request, "status": cmd_status, "sync": cmd_sync, "ship": cmd_ship}
    try:
        return handlers[args.command](Meta(Path.cwd()), args)
    except Failure as failure:
        print(f"ERROR  {failure}", file=sys.stderr)
        return 1
    except (OSError, yaml.YAMLError, KeyError) as error:
        print(f"ERROR  {type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
