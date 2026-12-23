"""Local single-operator profiles. Never persist or return access tokens."""

import json
import os
import re
import shutil
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import ValidationError

from . import services
from .board import Board, human_error
from .catalog import git, inventory, load
from .schema import Config
from .services import check
from .workspace import digest, write

SERVICES = ("JIRA", "BITBUCKET", "KIMI")
PUBLIC = tuple(s + "_URL" for s in SERVICES) + ("KIMI_MODEL", "OPENCODE_MODEL")
PROFILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}")
DEFAULT = "default"


def clean_remote(value):
    check(
        value and not re.search(r"(?i)https?://[^/]*@|://[^/]*:[^/]*@|[?#\r\n]", value),
        "Origin adresinde kimlik bilgisi veya parametre olamaz.",
    )
    return value


def inspect_repo(folder):
    path = Path(folder).expanduser().resolve()
    try:
        check(
            path.is_dir() and Path(git(path, "rev-parse", "--show-toplevel")).resolve() == path,
            "Git kökü bulunamadı.",
        )
        remote = git(path, "remote", "get-url", "origin")
        refs = git(
            path, "for-each-ref", "--format=%(refname:strip=3)", "refs/remotes/origin"
        ).splitlines()
    except (ValueError, OSError):
        raise ValueError("Yerel Git kökünü ve origin ayarını kontrol et.") from None
    clean_remote(remote)
    parts = remote.removesuffix(".git").replace(":", "/").split("/")
    slug = parts[-1]
    project = parts[-2] if len(parts) > 1 and re.fullmatch(r"[\w.-]+", parts[-2]) else ""
    base = next((b for b in ("develop", "main", "master") if b in refs), None)
    check(base, "origin üzerinde develop, main veya master bulunamadı. Hedef dalı elle gir.")
    return dict(path=str(path), remote=remote, slug=slug, project=project, base=base)


def public_values(raw):
    check(isinstance(raw, dict) and set(raw) <= set(PUBLIC), "Bilinmeyen bağlantı alanı.")
    result = {}
    for key in PUBLIC:
        value = raw.get(key, "")
        check(
            isinstance(value, str)
            and len(value) <= 1000
            and all(c.isprintable() for c in value),
            "Geçersiz alan.",
        )
        value = value.strip()
        if value and key.endswith("_URL"):
            url = urlsplit(value)
            check(
                url.scheme == "https"
                and url.hostname
                and not url.username
                and "@" not in url.netloc
                and not url.query
                and not url.fragment
                and not any(c.isspace() for c in value)
                and "\\" not in value,
                key + " için kimlik bilgisi içermeyen HTTPS adresi gerekli.",
            )
            value = value.rstrip("/")
        result[key] = value
    return result


def parse_config(raw):
    try:
        cfg = Config.model_validate(raw)
    except ValidationError as e:
        err = e.errors()[0]
        raise ValueError(
            "Geçersiz alan · " + " / ".join(map(str, err["loc"])) + " · " + err["type"]
        ) from None
    check(
        not cfg.acceptance_field or re.fullmatch(r"customfield_[0-9]+", cfg.acceptance_field),
        "Kabul alanı customfield_12345 biçiminde olmalı.",
    )
    for r in cfg.repos.values():
        clean_remote(r.remote)
    return cfg.model_dump()


class Console:
    """Serialize settings changes and prevent old tabs acting on a new profile."""

    def __init__(self, path):
        self.lock = threading.RLock()
        self.default = Path(path).resolve()
        local = self.default.parent / ".local"
        self.root = local / "profiles"
        self.options = local / ("office-" + self.default.stem + ".json")
        self.board = None
        self.problem = ""
        self.profile = DEFAULT
        self.version = 0
        self.builtin = False
        self.external_config = os.getenv("OPENCODE_CONFIG")
        if self.options.is_file():
            prefs = json.loads(self.options.read_text(encoding="utf8"))
            values = public_values(prefs["values"])
            # Explicit environment variables take precedence at launch.
            for field in PUBLIC:
                if values[field] and field not in os.environ:
                    if field.endswith("_URL") and os.getenv(field[:-3] + "TOKEN"):
                        continue
                    os.environ[field] = values[field]
            self.set_provider(prefs.get("builtin", False))
            if prefs["profile"] in self.profiles():
                self.profile = prefs["profile"]
        self.activate(self.profile)

    def profiles(self):
        result = {DEFAULT: self.default}
        if self.root.is_dir() and not self.root.is_symlink():
            for p in sorted(self.root.iterdir()):
                cfg = p / "repos.local.json"
                if (
                    p.name != DEFAULT
                    and PROFILE.fullmatch(p.name)
                    and not p.is_symlink()
                    and cfg.is_file()
                    and not cfg.is_symlink()
                ):
                    result[p.name] = cfg
        return result

    def activate(self, name):
        path = self.profiles()[name]
        if self.board:
            self.board.pool.shutdown()
        self.board = None
        self.profile = name
        self.path = path
        self.problem = ""
        if path.is_file():
            try:
                self.board = Board(path)
            except Exception as e:
                self.problem = human_error(e)
        self.version += 1

    def set_provider(self, builtin):
        self.builtin = builtin
        if builtin:
            os.environ["OPENCODE_CONFIG"] = str(
                Path(__file__).resolve().parents[1] / "examples/opencode.v1.json"
            )
        elif self.external_config:
            os.environ["OPENCODE_CONFIG"] = self.external_config
        else:
            os.environ.pop("OPENCODE_CONFIG", None)

    def values(self):
        return public_values({k: os.getenv(k, "") for k in PUBLIC})

    def persist(self):
        write(
            self.options, dict(values=self.values(), profile=self.profile, builtin=self.builtin)
        )

    def describe(self):
        raw = None
        if self.path.is_file():
            try:
                raw = parse_config(json.loads(self.path.read_text(encoding="utf8")))
            except ValueError:
                self.problem = "Envanter okunamadı. Veriyi korumak için yeni profil oluştur."
        return dict(
            values=self.values(),
            present={s: bool(os.getenv(s + "_TOKEN")) for s in SERVICES},
            config=raw,
            profiles=list(self.profiles()),
            profile=self.profile,
            builtin=self.builtin,
            problem=self.problem,
            opencode=bool(shutil.which("opencode")),
            revision=digest(
                [
                    self.version,
                    self.path.read_bytes().hex() if self.path.is_file() else "",
                    self.values(),
                ]
            ),
            locked=any((self.path.parent / ".local/tasks").glob("*/state.json")),
        )

    def configure(self, data):
        current = self.describe()
        check(
            data.get("revision") == current["revision"],
            "Ayarlar değişti. Pencereyi kapatıp tekrar aç.",
        )
        values = public_values(data["values"])
        tokens = data.get("tokens", {})
        check(
            isinstance(tokens, dict)
            and set(tokens) <= set(SERVICES)
            and all(
                isinstance(v, str) and v.isascii() and v.isprintable() and len(v) <= 8192
                for v in tokens.values()
            ),
            "Geçersiz erişim anahtarı.",
        )
        for k, v in tokens.items():
            check(not v or values[k + "_URL"], "Önce servis adresini gir.")
        builtin = data.get("builtin", False) is True
        if builtin:
            values["OPENCODE_MODEL"] = "internal/kimi"
        name = data.get("name", "").strip()
        new_path = self.path
        if name:
            check(
                PROFILE.fullmatch(name)
                and name not in self.profiles()
                and not self.root.is_symlink()
                and not (self.root / name).exists(),
                "Benzersiz bir profil adı gir. Harf, rakam, - veya _ kullan.",
            )
            new_path = self.root / name / "repos.local.json"
        if data.get("pilot"):
            check(name, "Pilot için yeni bir profil adı gerekli.")
            from demo import setup

            new_path.parent.mkdir(parents=True, exist_ok=False)
            cfg = setup(new_path.parent)
            raw = json.loads(cfg.read_text(encoding="utf8"))
            raw.update(synthetic=True, driver=data["driver"])
            write(cfg, parse_config(raw))
        elif data.get("config") is not None:
            model = parse_config(data["config"])
            check(
                model["synthetic"] == bool((current["config"] or {}).get("synthetic")),
                "Pilot yayın sınırı değiştirilemez.",
            )
            if name or model != current["config"]:
                check(
                    name or not current["locked"],
                    "Kayıtlı görevleri korumak için Akış sekmesinden yeni bir profil adı gir.",
                )
                check(
                    name or not self.path.exists() or current["config"],
                    "Yeni profil adı gerekli.",
                )
                for r in model["repos"].values():
                    r["path"] = str((self.path.parent / r["path"]).resolve())
                new_path.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=new_path.parent) as tmp:
                    check_path = Path(tmp) / "check.json"
                    write(check_path, model)
                    inv = inventory(load(check_path))
                    for n, row in inv.items():
                        check(
                            row["files"],
                            n + " için izinli kaynak bulunamadı. Dosya desenlerini kontrol et.",
                        )
                write(new_path, model)
        else:
            check(not name, "Yeni profile en az bir repo ekle.")
        for service in SERVICES:
            key = service + "_TOKEN"
            if (
                service in tokens
                or values[service + "_URL"] != current["values"][service + "_URL"]
            ):
                os.environ.pop(key, None)
            if tokens.get(service):
                os.environ[key] = tokens[service].strip()
        for k, v in values.items():
            if v:
                os.environ[k] = v
            else:
                os.environ.pop(k, None)
        self.set_provider(builtin)
        self.activate(name or self.profile)
        self.persist()
        return {
            "ok": True,
            "profile": self.profile,
            "ready": bool(self.board),
            "problem": self.problem,
        }

    def api(self, payload):
        with self.lock:
            op = payload["op"]
            if op == "settings":
                return self.describe()
            if op == "inspect":
                return inspect_repo(payload["path"])
            if op in ("configure", "switch"):
                check(
                    not self.board or not self.board.jobs,
                    "Önce çalışan işlemin bitmesini bekle.",
                )
                if op == "configure":
                    return self.configure(payload)
                check(payload.get("profile") in self.profiles(), "Profil bulunamadı.")
                self.activate(payload["profile"])
                self.persist()
                return {"ok": True}
            if op == "probe":
                service = payload["service"]
                if service == "JIRA":
                    services.api(service, "/rest/api/2/myself")
                elif service == "BITBUCKET":
                    services.api(service, "/rest/api/1.0/projects?limit=1")
                elif service == "KIMI":
                    services.api(service, "/models")
                else:
                    raise ValueError("Bilinmeyen servis")
                return {"ok": True}
            if op == "list":
                result = (
                    self.board.summary()
                    if self.board
                    else {"tasks": [], "repos": {}, "setup": True, "problem": self.problem}
                )
                result.update(profile=self.profile, version=self.version)
                return result
            check(self.board, "Ayarlar ekranından en az bir repo tanımla.")
            check(payload.get("version") == self.version, "Profil değişti. Ekranı yenile.")
            return self.board.api(payload)
