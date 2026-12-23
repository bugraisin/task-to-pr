"""Network adapters for trusted endpoints. The model never supplies a URL."""

import json
import os
import re
from urllib import error, parse, request


def check(condition, message):
    if not condition:
        raise ValueError(message)


def key_ok(key):
    check(re.fullmatch(r"[A-Z][A-Z0-9_]*-[1-9][0-9]{0,11}", key), "Invalid Jira key")
    return key


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def api(service, endpoint, data=None):
    url = os.environ[service + "_URL"].rstrip("/")
    u = parse.urlsplit(url)
    check(
        u.scheme == "https"
        and u.hostname
        and u.username is None
        and not u.query
        and not u.fragment,
        "HTTPS base URL required",
    )
    token = os.environ[service + "_TOKEN"]
    check(token.strip(), f"Missing {service} token")
    req = request.Request(
        url + endpoint,
        json.dumps(data).encode() if data is not None else None,
        {
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with request.build_opener(NoRedirect).open(
            req, timeout=180 if service == "KIMI" else 30
        ) as response:
            raw = response.read(4_000_001)
            check(len(raw) <= 4_000_000, "Response too large")
            return json.loads(raw)
    except error.HTTPError as exc:
        raise ValueError(
            f"{service}: HTTP {exc.code}. Check permissions and endpoint."
        ) from None
    except error.URLError:
        raise ValueError(f"{service}: connection failed. Check network and CA.") from None


def jira(key, custom=None):
    fields = "summary,description,components,issuelinks,subtasks"
    if custom:
        check(re.fullmatch(r"customfield_[0-9]+", custom), "Invalid Jira custom field")
        fields += "," + custom
    return api("JIRA", "/rest/api/2/issue/" + key_ok(key) + "?fields=" + fields)


def issue_view(issue, key, custom):
    check(issue["key"] == key_ok(key), "Unexpected Jira key")
    f = issue["fields"]
    linked = [
        link[k]["key"]
        for link in f.get("issuelinks", [])
        for k in ("inwardIssue", "outwardIssue")
        if k in link
    ]
    view = {
        "key": key,
        "summary": f["summary"],
        "description": f.get("description") or "",
        "components": [c["name"] for c in f.get("components", [])],
        "linked": linked,
        "subtasks": [s["key"] for s in f.get("subtasks", [])],
        "acceptance": f.get(custom) if custom else None,
    }
    check(
        len(json.dumps(view, ensure_ascii=False)) < 24000,
        "Issue too long. Narrow it first.",
    )
    return view


def pr_endpoint(repo):
    return f"/rest/api/1.0/projects/{repo.project}/repos/{repo.slug}/pull-requests"


def payload(repo, key, title, description):
    def ref(name):
        return {
            "id": "refs/heads/" + name,
            "repository": {"slug": repo.slug, "project": {"key": repo.project}},
        }

    return {
        "title": (key + " " + title.replace("\n", " "))[:200],
        "description": description,
        "fromRef": ref("feature/" + key),
        "toRef": ref(repo.base),
    }


def existing(repo, key):
    """Do not duplicate a PR after a timeout. Never assume a partial page is exhaustive."""
    start = 0
    source = "refs/heads/feature/" + key_ok(key)
    for _ in range(20):
        params = parse.urlencode(
            {
                "state": "ALL",
                "direction": "OUTGOING",
                "at": source,
                "limit": 100,
                "start": start,
            }
        )
        page = api("BITBUCKET", pr_endpoint(repo) + "?" + params)
        for pr in page["values"]:
            if pr["fromRef"]["id"] != source:
                continue
            for side in ("fromRef", "toRef"):
                r = pr[side]["repository"]
                check(
                    (r["slug"], r["project"]["key"]) == (repo.slug, repo.project),
                    "Cross-repo PR conflict",
                )
            check(
                pr["toRef"]["id"] == "refs/heads/" + repo.base and pr["state"] == "OPEN",
                "Existing PR conflict. Inspect manually.",
            )
            return pr
        if page["isLastPage"]:
            return None
        start = int(page["nextPageStart"])
    raise ValueError("PR lookup incomplete")


def preflight(cfg, commits):
    # Fail before the first push on configuration/authentication errors.
    for n in commits:
        r = cfg.repos[n]
        result = api("BITBUCKET", pr_endpoint(r).removesuffix("/pull-requests"))
        check(
            (result["slug"], result["project"]["key"]) == (r.slug, r.project),
            "Wrong destination",
        )


def ensure_pr(repo, key, body, sha):
    pr = existing(repo, key) or api("BITBUCKET", pr_endpoint(repo), body)
    check(
        pr["fromRef"]["id"] == body["fromRef"]["id"]
        and pr["toRef"]["id"] == body["toRef"]["id"],
        "PR target mismatch",
    )
    check(
        pr["fromRef"].get("latestCommit") == sha,
        "PR HEAD mismatch. Check Bitbucket before retry.",
    )
    return pr["links"]["self"][0]["href"]
