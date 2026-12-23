"""Work only on pinned Git commits in separate, reviewable feature worktrees."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from .catalog import allowed, clean_env, git, origin, safe_path
from .services import check


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2),
        encoding="utf8",
    )
    tmp.replace(path)


def validate_plan(intent, plan, ctx, cfg):
    ids = {a["id"] for a in intent["acceptance"]}
    check(ids and len(ids) == len(intent["acceptance"]), "Duplicate acceptance ID")
    covered = set()
    names = set()
    for change in plan["changes"]:
        n = change["repo"]
        check(n in ctx and n not in names, "Unknown or repeated repo")
        names.add(n)
        r = cfg.repos[n]
        check(
            any(change["evidence"] in src for src in ctx[n]["sources"].values()),
            f"{n}: unsupported evidence",
        )
        paths = change["files"]
        check(len({s.casefold() for s in paths}) == len(paths), "Duplicate path")
        for path in paths:
            check(allowed(r, path), f"{n}: disallowed file {path}")
        for ac, suite in change["checks"].items():
            check(suite in r.tests and ac in ids, "Unknown suite or AC")
            covered.add(ac)
    check(covered == ids, "Unmapped acceptance criteria")


def branch(root, r, sha, name):
    origin(Path(r.path), r)
    check(not root.exists(), "Existing worktree. Inspect before continuing.")
    check(
        git(r.path, "rev-parse", "refs/remotes/origin/" + r.base) == sha,
        "Stale base. Re-plan.",
    )
    git(r.path, "worktree", "add", "-b", name, str(root), sha)
    check(git(root, "rev-parse", "HEAD") == sha, "Incorrect worktree base")


def check_branch(root, sha, name):
    check(
        git(root, "branch", "--show-current") == name and git(root, "rev-parse", "HEAD") == sha,
        "Unexpected branch or HEAD",
    )


def read_files(root, paths):
    result = {}
    for name in paths:
        path = safe_path(root, name)
        check(not path.exists() or path.stat().st_size <= 64000, "File too large")
        result[name] = path.read_text(encoding="utf8") if path.exists() else None
    check(
        sum(len(s or "") for s in result.values()) <= 96000,
        "Change set too large. Split the task.",
    )
    return result


def patched(files, edits):
    updates = {}
    for e in edits:
        name, old, new = e["path"], e["old"], e["new"]
        check(name in files and name not in updates, "Unplanned or duplicate edit")
        content = files[name]
        if content is None:
            check(
                old == "" and new.strip(),
                "New file requires empty old and nonempty new",
            )
            updates[name] = new
        else:
            check(old and content.count(old) == 1, "Edit anchor missing or ambiguous")
            updates[name] = content.replace(old, new, 1)
        check(
            updates[name] != content
            and "\x00" not in updates[name]
            and len(updates[name].encode()) <= 64000,
            "Invalid or empty change",
        )
    return updates


def apply(root, updates):
    for name, text in updates.items():
        path = safe_path(root, name)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf8", newline="")


def snapshot(root, paths, sha, branch_name):
    check_branch(root, sha, branch_name)
    present = [p for p in paths if safe_path(root, p).is_file()]
    check(present, "No files")
    git(root, "add", "--", *present)
    changes = set(
        git(root, "diff", "--cached", "--name-only", "-z", sha).strip("\0").split("\0")
    )
    check(changes and changes <= set(paths), "Missing changes or out-of-scope files")
    check(
        not git(root, "diff", "--cached", "--name-only", "--diff-filter=DTUXB", sha),
        "Unsupported file operation",
    )
    check(
        not git(root, "diff", "--name-only")
        and not git(root, "ls-files", "--others", "--exclude-standard"),
        "Unstaged or untracked changes",
    )
    git(root, "diff", "--cached", "--check", sha)
    diff = git(root, "diff", "--no-ext-diff", "--no-textconv", "--cached", sha)
    check(
        len(diff) <= 60000 and "GIT binary patch" not in diff and "Binary files " not in diff,
        "Diff too large or binary",
    )
    return {"tree": git(root, "write-tree"), "diff": diff}


def test_repo(root, repo, timeout, folder):
    results = {}
    for suite, args in repo.tests.items():
        cmd = [sys.executable if a == "{python}" else a for a in args]
        log = folder / (suite + ".log")
        folder.mkdir(exist_ok=True, parents=True)
        with log.open("wb") as out:
            try:
                proc = subprocess.run(
                    cmd,
                    check=False,
                    cwd=root,
                    env=clean_env(),
                    timeout=timeout,
                    stdout=out,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    shell=False,
                )
                code = proc.returncode
            except subprocess.TimeoutExpired:
                code = 124
            except OSError:
                code = 127
        results[suite] = {"code": code, "log": str(log)}
    return results


def publish_ref(root, repo, sha, feature, base):
    origin(root, repo)
    target = "refs/heads/" + feature
    refs = git(root, "ls-remote", "origin", "refs/heads/" + repo.base, target, network=True)
    found = {line.split()[1]: line.split()[0] for line in refs.splitlines()}
    check(
        found.get("refs/heads/" + repo.base) == base,
        "Upstream target moved. Inspect and re-plan.",
    )
    if target in found:
        check(found[target] == sha, "Existing remote feature branch differs")
    else:
        git(root, "push", "origin", sha + ":" + target, network=True)
    check(
        git(root, "ls-remote", "origin", target, network=True).split()[0] == sha,
        "Remote SHA mismatch",
    )
