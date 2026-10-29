"""Shared metadata board. GitHub file SHA is the compare-and-swap token."""

from __future__ import annotations

import argparse
import base64
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import uuid


DEFAULT_REPO = "tussienorway/hermes-swarm-core"
DEFAULT_REF = "coordination/live"
BOARD_PATH = "coordination/board.json"


class BoardError(Exception):
    """An invalid request or unavailable coordination authority."""


class Conflict(BoardError):
    """A confirmed failed CAS; nothing from this attempt was written."""


class UncertainWrite(BoardError):
    """A write may have reached GitHub; reconcile its receipt before proceeding."""


def utcnow():
    return datetime.now(timezone.utc)


def stamp(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def instant(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None:
            raise ValueError()
        return result
    except (ValueError, TypeError, AttributeError) as exc:
        raise BoardError("Invalid timezone-aware timestamp") from exc


def text(value, name, limit=240):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise BoardError(f"Invalid {name}: nonempty text up to {limit} characters required")
    if any(ord(c) < 32 for c in value):
        raise BoardError(f"Invalid control character in {name}")
    return value


def repo_name(value):
    value = text(value, "repository").lower()
    if not re.fullmatch(r"[a-z0-9_.-]+/[a-z0-9_.-]+", value):
        raise BoardError("Repository must be owner/name")
    return value


def scope(value):
    value = text(value, "file scope").replace("\\", "/").casefold()
    if value == ".":
        return value
    value = value.removesuffix("/")
    parts = value.split("/")
    if any(p in ("", ".", "..", ".git") for p in parts) or re.search(r"[:*?\[\]{}]", value):
        raise BoardError("Use a relative file/directory prefix without traversal or globs")
    if any(p != p.rstrip(". ") for p in parts):
        raise BoardError("Trailing dots/spaces are ambiguous on Windows")
    return value


def overlaps(left, right):
    return left == "." or right == "." or left == right or left.startswith(right + "/") or right.startswith(left + "/")


def checkout_name(value):
    value = text(value, "checkout", 500).replace("\\", "/").casefold().rstrip("/")
    if not (value.startswith("/") or re.match(r"^[a-z]:/", value)):
        raise BoardError("Checkout must be an absolute path on the named host")
    if any(p in (".", "..") for p in value.split("/")):
        raise BoardError("Checkout cannot contain traversal")
    if any(p and p != p.rstrip(". ") for p in value.split("/")):
        raise BoardError("Checkout has an ambiguous Windows alias")
    return posixpath.normpath(value)


def conflict_reasons(current, claim):
    same_repo = current["repo"] == claim["repo"]
    reasons = []
    if same_repo and current["branch"].casefold() == claim["branch"].casefold():
        reasons.append("branch")
    if current["host"] == claim["host"] and current["checkout"] == claim["checkout"]:
        reasons.append("checkout")
    if same_repo and (current["task"].casefold() == claim["task"].casefold() or any(overlaps(a, b) for a in current["paths"] for b in claim["paths"])):
        reasons.append("task/file scope")
    if any(overlaps(a, b) for a in current["resources"] for b in claim["resources"]):
        reasons.append("shared resource")
    return reasons


def fresh_board():
    return {"schema_version": 1, "paused": False, "pause_reason": "", "claims": [], "notes": [], "receipts": {}}


def validate(board):
    """Never turn an unknown/corrupt board into an empty set of reservations."""
    if not isinstance(board, dict) or board.get("schema_version") != 1:
        raise BoardError("Unsupported board schema")
    if not isinstance(board.get("paused"), bool) or not isinstance(board.get("pause_reason"), str):
        raise BoardError("Invalid pause state")
    if not isinstance(board.get("claims"), list) or not isinstance(board.get("notes"), list) or not isinstance(board.get("receipts"), dict):
        raise BoardError("Invalid board collections")
    seen = set()
    for claim in board["claims"]:
        if not isinstance(claim, dict):
            raise BoardError("Invalid claim")
        for key in ("id", "owner", "branch", "host", "task"):
            text(claim.get(key), key)
        if claim["id"] in seen:
            raise BoardError("Duplicate claim ID")
        seen.add(claim["id"])
        if repo_name(claim.get("repo")) != claim["repo"] or checkout_name(claim.get("checkout")) != claim["checkout"] or claim["host"].casefold() != claim["host"]:
            raise BoardError("Noncanonical repository, host or checkout")
        if claim.get("state") not in ("active", "observed", "released"):
            raise BoardError("Unknown claim state")
        if not isinstance(claim.get("paths"), list) or not isinstance(claim.get("resources"), list):
            raise BoardError("Invalid scopes")
        if not claim["paths"] and not claim["resources"]:
            raise BoardError("Claim needs a file scope or resource")
        for path in claim["paths"]:
            if scope(path) != path:
                raise BoardError("File scope is not canonical")
        for resource in claim["resources"]:
            if scope(resource) != resource:
                raise BoardError("Resource is not canonical")
        instant(claim.get("updated_at"))
        instant(claim.get("expires_at"))
    reservations = [c for c in board["claims"] if c["state"] != "released"]
    for i, current in enumerate(reservations):
        if any(conflict_reasons(current, other) for other in reservations[i + 1:]):
            raise BoardError("Existing board contains conflicting reservations; resolve explicitly")
    for note in board["notes"]:
        if not isinstance(note, dict):
            raise BoardError("Invalid note")
        text(note.get("owner"), "note owner")
        text(note.get("text"), "note", 1200)
        instant(note.get("at"))
    for operation_id, receipt in board["receipts"].items():
        text(operation_id, "operation ID")
        if not isinstance(receipt, dict) or "result" not in receipt:
            raise BoardError("Invalid operation receipt")
        instant(receipt.get("at"))
    return board


def make_claim(*, owner, repo, branch, host, checkout, task, paths=(), resources=(), minutes=60, claim_id=None, now=None, observed=False):
    if isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= 240:
        raise BoardError("Lease must be 1..240 minutes")
    now = now or utcnow()
    return {"id": claim_id or str(uuid.uuid4()), "owner": text(owner, "owner"),
            "repo": repo_name(repo), "branch": text(branch, "branch"),
            "host": text(host, "host").casefold(), "checkout": checkout_name(checkout),
            "task": text(task, "task"), "paths": sorted(set(map(scope, paths))),
            "resources": sorted(set(map(scope, resources))), "state": "observed" if observed else "active",
            "updated_at": stamp(now), "expires_at": stamp(now + timedelta(minutes=minutes))}


def claim_work(board, claim):
    if board["paused"]:
        raise BoardError("Board paused: " + board["pause_reason"])
    validate({**fresh_board(), "claims": [claim]})
    for current in board["claims"]:
        if current["id"] == claim["id"]:
            raise BoardError("Claim ID already exists")
        if current["state"] == "released":
            continue
        reasons = conflict_reasons(current, claim)
        if reasons:
            raise BoardError(f"Reserved by {current['owner']} ({current['id']}): {', '.join(reasons)}; expired claims still block")
    board["claims"].append(claim)
    return claim


def owned(board, claim_id, owner):
    for claim in board["claims"]:
        if claim["id"] == claim_id and claim["owner"] == owner and claim["state"] in ("active", "observed"):
            return claim
    raise BoardError("No active claim with this exact claim ID and owner")


def assert_owned(board, claim_id, owner, *, repo, branch, host, checkout, paths=(), resources=(), now=None):
    validate(board)
    claim = owned(board, claim_id, owner)
    if claim["state"] == "observed":
        raise BoardError("Observed reservation only: the worker must adopt it before it grants ownership")
    if board["paused"] or instant(claim["expires_at"]) <= (now or utcnow()):
        raise BoardError("Paused or expired: stop writing; resolve ownership before continuing")
    expected = (repo_name(repo), branch, host.casefold(), checkout_name(checkout))
    if expected != (claim["repo"], claim["branch"], claim["host"], claim["checkout"]):
        raise BoardError("Repository/branch/host/checkout does not match the claim")
    for path in map(scope, paths):
        if not any(prefix == "." or path == prefix or path.startswith(prefix + "/") for prefix in claim["paths"]):
            raise BoardError("Unowned file scope: " + path)
    for resource in map(scope, resources):
        if resource not in claim["resources"]:
            raise BoardError("Unowned resource: " + resource)
    return claim


class GitHubStore:
    """Uses the caller's gh authentication; no tokens are read or logged."""

    def __init__(self, repo=DEFAULT_REPO, ref=DEFAULT_REF):
        self.repo = repo_name(repo)
        if not ref.startswith("coordination/") or not re.fullmatch(r"[a-zA-Z0-9_./-]+", ref):
            raise BoardError("Live metadata must use a coordination/ branch")
        self.ref = ref
        self.endpoint = f"repos/{self.repo}/contents/{BOARD_PATH}"

    def request(self, method, endpoint, payload=None):
        args = ["gh", "api", "--method", method, endpoint]
        if payload is not None:
            args += ["--input", "-"]
        try:
            result = subprocess.run(args, input=json.dumps(payload).encode("utf-8") if payload is not None else None,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)
        except subprocess.TimeoutExpired as exc:
            if method != "GET":
                raise UncertainWrite("GitHub write timed out") from exc
            raise BoardError("GitHub read timed out; no cached permission to write") from exc
        except OSError as exc:
            raise BoardError("Could not execute gh") from exc
        if result.returncode:
            error = result.stderr.decode("utf-8", errors="replace")
            status = re.search(r"HTTP (\d{3})", error)
            if method == "PUT" and status and status.group(1) == "409":
                raise Conflict("Confirmed GitHub SHA conflict")
            if method != "GET" and (not status or status.group(1).startswith("5")):
                raise UncertainWrite("GitHub write result is uncertain")
            raise BoardError("GitHub request failed" + (" (HTTP " + status.group(1) + ")" if status else ""))
        try:
            return json.loads(result.stdout.decode("utf-8"))
        except (ValueError, UnicodeError) as exc:
            if method != "GET":
                raise UncertainWrite("Invalid GitHub write response") from exc
            raise BoardError("Invalid GitHub read response") from exc

    def read(self):
        from urllib.parse import quote
        result = self.request("GET", self.endpoint + "?ref=" + quote(self.ref, safe=""))
        try:
            raw = base64.b64decode(result["content"])
            if len(raw) > 700_000:
                raise BoardError("Board is too large; archive with explicit ownership")
            return validate(json.loads(raw.decode("utf-8"))), result["sha"]
        except (KeyError, ValueError, UnicodeError) as exc:
            raise BoardError("Missing or corrupt GitHub board; do not recreate it") from exc

    def write(self, board, sha, operation_id):
        validate(board)
        content = json.dumps(board, ensure_ascii=True, indent=2).encode("ascii") + b"\n"
        if len(content) > 700_000:
            raise BoardError("Board is too large; archive with explicit ownership")
        payload = {"message": "coordination: " + operation_id, "branch": self.ref,
                   "content": base64.b64encode(content).decode("ascii")}
        if sha is not None:
            payload["sha"] = sha
        self.request("PUT", self.endpoint, payload)


def transact(store, operation_id, mutate, now=None):
    """Recheck every ownership constraint after each *confirmed* CAS conflict."""
    for _ in range(4):
        board, sha = store.read()
        validate(board)
        if operation_id in board["receipts"]:
            return board["receipts"][operation_id]["result"]
        candidate = copy.deepcopy(board)
        result = mutate(candidate)
        candidate["receipts"][operation_id] = {"at": stamp(now or utcnow()), "result": copy.deepcopy(result)}
        try:
            store.write(candidate, sha, operation_id)
            return result
        except Conflict:
            continue
        except UncertainWrite as exc:
            try:
                observed, _ = store.read()
                validate(observed)
                if operation_id in observed["receipts"]:
                    return observed["receipts"][operation_id]["result"]
            except BoardError:
                pass
            raise BoardError(f"Unconfirmed write {operation_id}; stop. Read status/receipts before retrying; do not start work.") from exc
    raise BoardError("Repeated concurrent updates; stop this claim attempt and choose independent work")


def mutate_claim(board, claim_id, owner, command, minutes=60):
    claim = owned(board, claim_id, owner)
    if command == "release":
        claim["state"] = "released"
    else:
        if board["paused"] or (command != "adopt" and (claim["state"] == "observed" or instant(claim["expires_at"]) <= utcnow())):
            raise BoardError("Cannot renew paused/expired work; release and claim again after checking scope")
        if command == "adopt" and claim["state"] != "observed":
            raise BoardError("Only an observed reservation can be adopted")
        if not 1 <= minutes <= 240:
            raise BoardError("Lease must be 1..240 minutes")
        claim["expires_at"] = stamp(utcnow() + timedelta(minutes=minutes))
        claim["state"] = "active"
    claim["updated_at"] = stamp(utcnow())
    return claim


def local_stop(target=None):
    roots = [Path.cwd()]
    if target is not None:
        roots.append(Path(target))
    return next((p / "STOP" for root in roots for p in (root, *root.parents) if (p / "STOP").exists()), None)


def verify_local_checkout(claim):
    """Run from the actual target checkout, including when code comes via PYTHONPATH."""
    if local_stop(claim["checkout"]):
        raise BoardError("Local STOP exists in target checkout")
    try:
        result = subprocess.run(["git", "rev-parse", "--show-toplevel", "--abbrev-ref", "HEAD"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False)
        lines = result.stdout.decode("utf-8").splitlines()
        if result.returncode or len(lines) != 2:
            raise BoardError("Cannot verify the current Git checkout")
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        raise BoardError("Cannot verify the current Git checkout") from exc
    if checkout_name(lines[0]) != claim["checkout"] or lines[1] != claim["branch"]:
        raise BoardError("Run from the actual reserved checkout and branch; use PYTHONPATH for coordination code")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default=DEFAULT_REPO)
    parser.add_argument("--ref", default=DEFAULT_REF)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    p = sub.add_parser("init", help="Create board on an existing, explicitly prepared coordination/ branch")
    p = sub.add_parser("claim")
    for key in ("owner", "repo", "branch", "host", "checkout", "task"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--paths", nargs="*", default=[])
    p.add_argument("--resources", nargs="*", default=[])
    p.add_argument("--minutes", type=int, default=60)
    p.add_argument("--id", default=None)
    p.add_argument("--observed", action="store_true", help="Reserve known external work without claiming worker acknowledgement")
    for command in ("renew", "release", "adopt", "check"):
        p = sub.add_parser(command)
        p.add_argument("--id", required=True)
        p.add_argument("--owner", required=True)
        if command in ("renew", "adopt"):
            p.add_argument("--minutes", type=int, default=60)
        if command == "check":
            for key in ("repo", "branch", "host", "checkout"):
                p.add_argument("--" + key, required=True)
            p.add_argument("--paths", nargs="*", default=[])
            p.add_argument("--resources", nargs="*", default=[])
    p = sub.add_parser("note")
    p.add_argument("--owner", required=True)
    p.add_argument("--text", required=True)
    for command in ("pause", "resume"):
        p = sub.add_parser(command)
        p.add_argument("--owner", required=True)
        p.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    try:
        store = GitHubStore(args.registry, args.ref)
        if args.command == "status":
            board, sha = store.read()
            for claim in board["claims"]:
                claim["lease_status"] = "released" if claim["state"] == "released" else "observed-blocking" if claim["state"] == "observed" else "fresh" if instant(claim["expires_at"]) > utcnow() else "stale-blocking"
            print(json.dumps({"sha": sha, **board}, ensure_ascii=True, indent=2))
            return 0
        if local_stop():
            raise BoardError("Local STOP exists: no writes or work checks")
        if args.command == "init":
            # A creation without SHA fails when a board already exists; never reset it.
            store.write(fresh_board(), None, "initialize-board")
            print('{"initialized": true}')
            return 0
        if args.command == "check":
            board, _ = store.read()
            verify_local_checkout(owned(board, args.id, args.owner))
            result = assert_owned(board, args.id, args.owner, repo=args.repo, branch=args.branch,
                                  host=args.host, checkout=args.checkout, paths=args.paths, resources=args.resources)
        else:
            operation_id = str(uuid.uuid4())
            if args.command == "claim":
                claim = make_claim(owner=args.owner, repo=args.repo, branch=args.branch, host=args.host,
                                   checkout=args.checkout, task=args.task, paths=args.paths,
                                   resources=args.resources, minutes=args.minutes, claim_id=args.id, observed=args.observed)
                if not args.observed:
                    verify_local_checkout(claim)
                mutate = lambda board: claim_work(board, claim)
            elif args.command in ("release", "renew", "adopt"):
                def mutate(board):
                    if args.command != "release":
                        verify_local_checkout(owned(board, args.id, args.owner))
                    return mutate_claim(board, args.id, args.owner, args.command, getattr(args, "minutes", 60))
            else:
                note = {"owner": text(args.owner, "owner"), "at": stamp(utcnow()),
                        "text": text(args.text if args.command == "note" else args.reason, "note", 1200)}
                def mutate(board):
                    if args.command != "note":
                        board["paused"] = args.command == "pause"
                        board["pause_reason"] = note["text"] if board["paused"] else ""
                    board["notes"].append(note)
                    board["notes"] = board["notes"][-100:]
                    return note
            result = transact(store, operation_id, mutate)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except BoardError as exc:
        print("COORDINATION_ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
