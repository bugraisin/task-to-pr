"""Inspect only registered Git trees, including Maven reactor and npm dependencies."""

import fnmatch
import json
import os
import re
import subprocess
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

from .schema import Config
from .services import check


def clean_env():
    # Prevent accidental inheritance. Not an OS sandbox.
    keep = "PATH HOME USER USERPROFILE SYSTEMROOT WINDIR TEMP TMP TMPDIR APPDATA LOCALAPPDATA PATHEXT COMSPEC JAVA_HOME MAVEN_HOME LANG LC_ALL"
    env = {k: os.environ[k] for k in keep.split() if k in os.environ}
    env.update(GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    return env


def git(path, *args, network=False):
    env = clean_env()
    if network and "SSH_AUTH_SOCK" in os.environ:
        env["SSH_AUTH_SOCK"] = os.environ["SSH_AUTH_SOCK"]
    proc = subprocess.run(
        ["git", "-C", str(path), *args],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        timeout=120,
    )
    if proc.returncode:
        raise ValueError(
            f"Git {args[0]} failed in {Path(path).name}: "
            + proc.stderr.decode(errors="replace")[:350]
        )
    return proc.stdout.decode("utf-8").rstrip("\n")


def origin(path, repo):
    for flags in (["--all"], ["--push", "--all"]):
        check(
            git(path, "remote", "get-url", *flags, "origin").splitlines() == [repo.remote],
            f"{path.name}: origin differs from registry",
        )


def allowed(repo, name):
    parts = name.split("/")
    return (
        len(name) < 240
        and all(
            re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", p)
            and not p.endswith(".")
            and not re.fullmatch(r"(con|nul|prn|aux|com[0-9]|lpt[0-9])(\..*)?", p, re.I)
            for p in parts
        )
        and not re.search(
            r"(secret|credential|password|token|private[_-]?key|^env\.)", name, re.I
        )
        and name.lower().endswith(
            (
                ".java",
                ".kt",
                ".py",
                ".ts",
                ".tsx",
                ".js",
                ".jsx",
                ".go",
                ".rs",
                ".cs",
                ".sql",
                ".proto",
                ".md",
                ".xml",
                ".json",
                ".vue",
            )
        )
        and any(fnmatch.fnmatchcase(name, p) for p in repo.include)
    )


def safe_path(root, name):
    path = root / name
    check(path.resolve().is_relative_to(root.resolve()), "Path escapes worktree")
    for part in PurePosixPath(name).parts:
        root = root / part
        check(not root.is_symlink(), "Symlinks forbidden")
    check(
        not path.exists() or (path.is_file() and path.stat().st_nlink == 1),
        "Unsafe file",
    )
    return path


def load(path):
    cfg = Config.model_validate_json(path.read_bytes())
    roots = set()
    for name, r in cfg.repos.items():
        p = (path.parent / r.path).resolve()
        check(
            p not in roots
            and p.is_dir()
            and Path(git(p, "rev-parse", "--show-toplevel")).resolve() == p,
            f"{name}: invalid/duplicate local Git root",
        )
        check(
            not re.match(r"https?://[^/]*@", r.remote),
            "Do not store credentials in remote URLs",
        )
        roots.add(p)
        r.path = str(p)
        origin(p, r)
        check(set(r.depends_on) <= cfg.repos.keys(), f"{name}: unknown dependency")
    return cfg


def entries(repo, sha):
    records = git(repo.path, "ls-tree", "-rlz", sha)
    result = {}
    for rec in records.split("\0"):
        if not rec:
            continue
        meta, name = rec.split("\t", 1)
        mode, kind, oid, size = meta.split()
        if mode in ("100644", "100755") and kind == "blob" and int(size) <= 64000:
            result[name] = oid
    return result


def blob(repo, oid):
    return git(repo.path, "cat-file", "blob", oid)


def identifiers(path, text):
    if path.endswith("package.json"):
        obj = json.loads(text)
        return obj.get("name"), set(obj.get("dependencies", {})) | set(
            obj.get("devDependencies", {})
        )
    check("<!DOCTYPE" not in text, "DTD not supported")
    root = ET.fromstring(text)
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    group = root.findtext("groupId") or root.findtext("parent/groupId")
    artifact = root.findtext("artifactId")
    deps = set()
    for dep in root.findall("dependencies/dependency"):
        g, a = dep.findtext("groupId"), dep.findtext("artifactId")
        if g == "${project.groupId}":
            g = group
        if g and a:
            deps.add(f"{g}:{a}")
    return (f"{group}:{artifact}" if group and artifact else None), deps


def inventory(cfg):
    owners, inv = {}, {}
    for name, r in cfg.repos.items():
        sha = git(
            r.path,
            "rev-parse",
            "--verify",
            "refs/remotes/origin/" + r.base + "^{commit}",
        )
        deps = set()
        files = entries(r, sha)
        manifests = [p for p in files if PurePosixPath(p).name in ("pom.xml", "package.json")]
        check(len(manifests) <= 200, "Too many manifests")
        for p in manifests:
            module, refs = identifiers(p, blob(r, files[p]))
            if module:
                check(
                    owners.setdefault(module, name) == name,
                    f"Ambiguous artifact {module}",
                )
            deps.update(refs)
        inv[name] = {
            "sha": sha,
            "manifests": manifests,
            "refs": sorted(deps),
            "files": {p: oid for p, oid in files.items() if allowed(r, p)},
        }
    for name, row in inv.items():
        row["deps"] = sorted(
            ({owners[d] for d in row.pop("refs") if d in owners} - {name})
            | set(cfg.repos[name].depends_on)
        )
    order(inv)
    return inv


def order(inv):
    from graphlib import TopologicalSorter

    return list(TopologicalSorter({n: row["deps"] for n, row in inv.items()}).static_order())


def route(issue, cfg, inv):
    components = {s.casefold() for s in issue["components"]}
    body = (issue["summary"] + " " + issue["description"]).casefold()
    why = {}
    for n, r in cfg.repos.items():
        matches = ["component: " + s for s in r.components if s.casefold() in components]
        matches += ["keyword: " + s for s in r.keywords if s.casefold() in body]
        if matches:
            why[n] = matches
    check(why, "No repository matched. Check your registry.")
    direct = list(why)
    for n in order(inv)[::-1]:
        if n in why:
            for dep in inv[n]["deps"]:
                why.setdefault(dep, []).append("required by " + n)
    for n, row in inv.items():
        for dep in set(row["deps"]) & set(direct):
            why.setdefault(n, []).append("uses " + dep)
    return {n: why[n] for n in order(inv) if n in why}


def context(issue, cfg, inv, why):
    words = set(
        re.findall(r"\w{3,}", (issue["summary"] + " " + issue["description"]).casefold())
    )
    result = {}
    for n, reasons in why.items():
        r, row = cfg.repos[n], inv[n]
        limit = cfg.context_chars // len(why)
        files = {}

        # A class name need not match the issue. Search the pinned Git tree too.
        terms = sorted((w for w in words if len(w) >= 5), key=lambda w: (-len(w), w))[:12]
        content_hits = set()
        if terms:
            args = [arg for word in terms for arg in ("-e", word)]
            output = subprocess.run(
                ["git", "-C", r.path, "grep", "-ilzIF", *args, row["sha"], "--", *r.include],
                env=clean_env(),
                capture_output=True,
                check=False,
                timeout=45,
            )
            check(output.returncode in (0, 1), "git grep failed")
            content_hits = {
                x.partition(":")[2]
                for x in output.stdout.decode("utf8", errors="replace").split(chr(0))
            }

        def rank(p):
            return (-sum(w in p.casefold() for w in words), p not in content_hits, len(p), p)

        paths = sorted(row["files"], key=rank)
        for p in paths[:60]:
            if limit < 100:
                break
            try:
                code = blob(r, row["files"][p])
            except UnicodeDecodeError:
                continue
            if not code or "\x00" in code:
                continue
            snippet = code[: min(7000, limit)]
            files[p] = snippet
            limit -= len(snippet)
        result[n] = {
            "reason": reasons,
            "conventions": r.conventions,
            "deps": row["deps"],
            "tests": list(r.tests),
            "sources": files,
            "omitted": len(paths) - len(files),
        }
    return result
