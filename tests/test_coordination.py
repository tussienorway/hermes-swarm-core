"""No network/model access: exercise ownership and real CAS interleavings."""

import copy
from datetime import timedelta
import json
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from coordination.board import (
    BoardError, Conflict, GitHubStore, UncertainWrite, assert_owned,
    claim_work, fresh_board, main, make_claim, mutate_claim, scope,
    stamp, transact, utcnow, validate, verify_local_checkout,
)


class MemoryStore:
    def __init__(self):
        self.board = fresh_board()
        self.revision = 0
        self.lock = threading.Lock()
        self.writes = 0

    def read(self):
        with self.lock:
            return copy.deepcopy(self.board), str(self.revision)

    def write(self, board, sha, operation_id):
        with self.lock:
            self.writes += 1
            if sha != str(self.revision):
                raise Conflict("race")
            self.board = copy.deepcopy(board)
            self.revision += 1


def candidate(**changes):
    fields = dict(owner="worker-a", repo="tussienorway/hermes-swarm-core",
                  branch="codex/a", host="tussie", checkout="C:/work/a",
                  task="coordination", paths=["coordination"], minutes=60)
    fields.update(changes)
    return make_claim(**fields)


class TestCoordination(unittest.TestCase):
    def test_two_simultaneous_claimants_cannot_both_win(self):
        store = MemoryStore()
        barrier = threading.Barrier(2)
        original_read = store.read
        calls = threading.local()

        def read():
            result = original_read()
            if not getattr(calls, "seen", False):
                calls.seen = True
                barrier.wait(timeout=5)
            return result

        store.read = read
        outcomes = []

        def worker(number):
            claim = candidate(owner=f"worker-{number}", branch=f"codex/{number}", checkout=f"C:/work/{number}")
            try:
                transact(store, f"operation-{number}", lambda b: claim_work(b, claim))
                outcomes.append("won")
            except BoardError:
                outcomes.append("blocked")

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertEqual(sorted(outcomes), ["blocked", "won"])
        self.assertEqual(len(store.board["claims"]), 1)

    def test_disjoint_cas_updates_preserve_both_workers(self):
        store = MemoryStore()
        first, second = candidate(), candidate(owner="worker-b", branch="codex/b", checkout="C:/work/b", task="memory", paths=["core/memory"])
        original_write = store.write
        raced = False

        def write(board, sha, operation_id):
            nonlocal raced
            if not raced:
                raced = True
                transact(store, "competitor", lambda b: claim_work(b, second))
            return original_write(board, sha, operation_id)

        store.write = write
        transact(store, "first", lambda b: claim_work(b, first))
        self.assertEqual({c["owner"] for c in store.board["claims"]}, {"worker-a", "worker-b"})

    def test_parent_child_and_case_conflict_but_sibling_prefix_is_free(self):
        board = fresh_board()
        claim_work(board, candidate(paths=["Core\\Memory/"]))
        for path in ["core", "CORE/memory/base.py", "core/memory"]:
            with self.subTest(path=path), self.assertRaises(BoardError):
                claim_work(board, candidate(owner="b", branch="b", checkout="/work/b", task="b", paths=[path]))
        claim_work(board, candidate(owner="b", branch="b", checkout="/work/b", task="b", paths=["core/memory_extra"]))
        self.assertEqual(len(board["claims"]), 2)

    def test_root_reserves_whole_repository(self):
        board = fresh_board()
        claim_work(board, candidate(paths=["."]))
        with self.assertRaises(BoardError):
            claim_work(board, candidate(owner="b", branch="b", checkout="/b", task="b", paths=["another/file.py"]))

    def test_branch_and_checkout_are_exclusive_even_for_disjoint_files(self):
        board = fresh_board()
        claim_work(board, candidate())
        for changes in [dict(branch="codex/a", checkout="/other"), dict(branch="codex/b", checkout="c:\\WORK\\A\\")]:
            with self.subTest(changes=changes), self.assertRaises(BoardError):
                claim_work(board, candidate(owner="b", task="b", paths=["elsewhere"], **changes))

    def test_same_checkout_path_on_other_host_is_independent(self):
        board = fresh_board()
        claim_work(board, candidate())
        claim_work(board, candidate(owner="b", branch="b", host="other-pc", task="b", paths=["elsewhere"]))
        self.assertEqual(len(board["claims"]), 2)

    def test_duplicate_checkout_slashes_cannot_bypass_ownership(self):
        board = fresh_board()
        claim_work(board, candidate())
        with self.assertRaises(BoardError):
            claim_work(board, candidate(owner="b", branch="b", task="b", paths=["other"], checkout="C://work//a"))

    def test_observation_blocks_others_but_is_not_worker_acknowledgement(self):
        board = fresh_board()
        claim = candidate(observed=True)
        claim_work(board, claim)
        with self.assertRaises(BoardError):
            self.check(board, claim)
        with self.assertRaises(BoardError):
            claim_work(board, candidate(owner="b", branch="b", checkout="/b"))
        with self.assertRaises(BoardError):
            mutate_claim(board, claim["id"], claim["owner"], "renew")
        mutate_claim(board, claim["id"], claim["owner"], "adopt")
        self.check(board, claim)

    def test_shared_inference_resource_is_exclusive_across_repositories(self):
        board = fresh_board()
        claim_work(board, candidate(resources=["tussie/inference"]))
        with self.assertRaises(BoardError):
            claim_work(board, candidate(owner="b", repo="tussienorway/majere-core", branch="b", checkout="/b", resources=["TUSSIE/inference"]))

    def test_expired_claim_blocks_takeover_and_check_and_renew(self):
        board = fresh_board()
        claim = candidate(now=utcnow() - timedelta(hours=2))
        claim_work(board, claim)
        with self.assertRaises(BoardError):
            claim_work(board, candidate(owner="b", branch="b", checkout="/b"))
        with self.assertRaises(BoardError):
            mutate_claim(board, claim["id"], claim["owner"], "renew")
        with self.assertRaises(BoardError):
            self.check(board, claim)

    def test_release_requires_exact_owner_and_then_frees_scope(self):
        board = fresh_board()
        claim = candidate()
        claim_work(board, claim)
        with self.assertRaises(BoardError):
            mutate_claim(board, claim["id"], "worker-b", "release")
        mutate_claim(board, claim["id"], claim["owner"], "release")
        claim_work(board, candidate(owner="worker-b"))
        self.assertEqual([c["state"] for c in board["claims"]], ["released", "active"])

    def check(self, board, claim, **changes):
        args = {k: claim[k] for k in ("repo", "branch", "host", "checkout")}
        args["paths"] = ["coordination/board.py"]
        args.update(changes)
        return assert_owned(board, claim["id"], claim["owner"], **args)

    def test_check_rejects_wrong_context_and_unowned_paths(self):
        board = fresh_board()
        claim = candidate()
        claim_work(board, claim)
        self.check(board, claim)
        for changes in [dict(branch="other"), dict(host="other"), dict(checkout="/other"), dict(repo="else/repo"), dict(paths=["core/memory"]), dict(resources=["tussie/inference"])]:
            with self.subTest(changes=changes), self.assertRaises(BoardError):
                self.check(board, claim, **changes)

    def test_pause_blocks_work_and_renew_but_allows_release(self):
        board = fresh_board()
        claim = candidate()
        claim_work(board, claim)
        board["paused"] = True
        board["pause_reason"] = "maintenance"
        for call in [lambda: self.check(board, claim), lambda: claim_work(board, candidate()), lambda: mutate_claim(board, claim["id"], claim["owner"], "renew")]:
            with self.assertRaises(BoardError):
                call()
        mutate_claim(board, claim["id"], claim["owner"], "release")

    def test_bad_paths_and_corrupt_board_fail_closed(self):
        for path in ["", "../core", "core/../x", "/absolute", "C:\\core", "core//memory", "core/*", ".git/config", "./core", "core./memory", "core /memory"]:
            with self.subTest(path=path), self.assertRaises(BoardError):
                scope(path)
        for board in [{}, {**fresh_board(), "claims": [{}]}, {**fresh_board(), "paused": "false"}, {**fresh_board(), "receipts": {"x": {}}}]:
            with self.assertRaises(BoardError):
                validate(board)

    def test_noncanonical_or_conflicting_stored_claims_fail_closed(self):
        for key, value in [("repo", "TussieNorway/hermes-swarm-core"), ("host", "TUSSIE"), ("checkout", "C:\\work\\a")]:
            board = fresh_board()
            board["claims"] = [candidate()]
            board["claims"][0][key] = value
            with self.subTest(key=key), self.assertRaises(BoardError):
                validate(board)
        board = fresh_board()
        board["claims"] = [candidate(), candidate(owner="other", branch="other", checkout="/other")]
        with self.assertRaisesRegex(BoardError, "conflicting reservations"):
            validate(board)

    def test_duplicate_operation_is_idempotent(self):
        store = MemoryStore()
        claim = candidate()
        one = transact(store, "stable-id", lambda b: claim_work(b, claim))
        two = transact(store, "stable-id", lambda b: self.fail("must not mutate twice"))
        self.assertEqual(one, two)
        self.assertEqual(store.writes, 1)

    def test_timeout_after_commit_reconciles_without_second_write(self):
        store = MemoryStore()
        write = store.write

        def ambiguous(board, sha, operation_id):
            write(board, sha, operation_id)
            raise UncertainWrite("response lost")

        store.write = ambiguous
        result = transact(store, "committed", lambda b: claim_work(b, candidate()))
        self.assertEqual(result["owner"], "worker-a")
        self.assertEqual(store.writes, 1)

    def test_timeout_without_receipt_is_not_retried(self):
        store = MemoryStore()
        attempts = []

        def ambiguous(*args):
            attempts.append(1)
            raise UncertainWrite("timeout")

        store.write = ambiguous
        with self.assertRaisesRegex(BoardError, "Unconfirmed write missing"):
            transact(store, "missing", lambda b: claim_work(b, candidate()))
        self.assertEqual(len(attempts), 1)

    def test_failed_reads_never_grant_cached_permission(self):
        store = MemoryStore()
        store.read = lambda: (_ for _ in ()).throw(BoardError("offline"))
        with self.assertRaises(BoardError):
            transact(store, "offline", lambda b: claim_work(b, candidate()))
        self.assertEqual(store.writes, 0)

    def test_github_http_errors_and_timeout_are_classified(self):
        store = GitHubStore()
        for status, error in [(409, Conflict), (403, BoardError), (422, BoardError), (503, UncertainWrite)]:
            response = subprocess.CompletedProcess([], 1, b"", f"gh: error (HTTP {status})".encode())
            with patch("coordination.board.subprocess.run", return_value=response), self.assertRaises(error):
                store.request("PUT", "endpoint", {})
        with patch("coordination.board.subprocess.run", side_effect=subprocess.TimeoutExpired("gh", 30)), self.assertRaises(UncertainWrite):
            store.request("PUT", "endpoint", {})

    def test_github_cannot_write_to_main_and_uses_sha_and_ascii(self):
        with self.assertRaises(BoardError):
            GitHubStore(ref="main")
        store = GitHubStore()
        with patch.object(store, "request") as request:
            store.write(fresh_board(), "previous-sha", "op")
        payload = request.call_args.args[2]
        self.assertEqual(payload["sha"], "previous-sha")
        self.assertEqual(payload["branch"], "coordination/live")

    def test_cli_stop_and_offline_exit_nonzero(self):
        with patch("coordination.board.local_stop", return_value=True):
            self.assertEqual(main(["note", "--owner", "a", "--text", "bounded metadata"]), 2)
        with patch.object(GitHubStore, "read", side_effect=BoardError("offline")):
            self.assertEqual(main(["status"]), 2)

    def test_stop_in_target_checkout_blocks_even_from_other_cwd(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "STOP").touch()
            claim = candidate(checkout=Path(folder).as_posix())
            with self.assertRaisesRegex(BoardError, "STOP exists in target"):
                verify_local_checkout(claim)

    def test_context_guard_verifies_real_git_root_and_branch(self):
        claim = candidate()
        response = subprocess.CompletedProcess([], 0, b"C:/work/a\ncodex/a\n", b"")
        with patch("coordination.board.subprocess.run", return_value=response):
            verify_local_checkout(claim)
        for stdout in [b"C:/work/other\ncodex/a\n", b"C:/work/a\nmain\n"]:
            response = subprocess.CompletedProcess([], 0, stdout, b"")
            with patch("coordination.board.subprocess.run", return_value=response), self.assertRaises(BoardError):
                verify_local_checkout(claim)


if __name__ == "__main__":
    unittest.main()
