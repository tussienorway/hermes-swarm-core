import multiprocessing
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from core.memory import SQLiteMemoryStore

def write_worker(path, worker):
    with SQLiteMemoryStore(path) as store:
        for i in range(20):
            store.put("workers", f"{worker}:{i}", {"i": i})

class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "memory.sqlite3"

    def tearDown(self):
        self.tmp.cleanup()

    def test_restart_unicode_and_json_types(self):
        payload = {"norsk": "Ødegården – blåbær", "items": [1, True, None]}
        with SQLiteMemoryStore(self.path) as store:
            store.put("hermes", "profile", payload)
        with SQLiteMemoryStore(self.path) as store:
            self.assertEqual(store.get("hermes", "profile").value, payload)
            self.assertTrue(store.get("hermes", "profile").updated_at.endswith("+00:00"))

    def test_namespace_isolation_and_parameterized_sql(self):
        key = "'; DROP TABLE swarm_memory_v1; --"
        with SQLiteMemoryStore(self.path) as s:
            s.put("a", key, 1)
            s.put("b", key, 2)
            self.assertEqual(s.get("a", key).value, 1)
            self.assertEqual(len(s.list("b")), 1)
            self.assertTrue(s.delete("a", key))
            self.assertFalse(s.delete("a", key))
            self.assertEqual(s.get("b", key).value, 2)
            self.assertIsNone(s.get("a", key))

    def test_replace_and_stable_pagination(self):
        with SQLiteMemoryStore(self.path) as s:
            for key in ["c", "a", "b"]:
                s.put("a", key, 1)
            s.put("a", "b", 2)
            self.assertEqual([m.key for m in s.list("a", limit=1, offset=1)], ["b"])
            self.assertEqual(s.get("a", "b").value, 2)
            self.assertEqual(len(s.list("a")), 3)

    def test_bad_values_preserve_previous_record(self):
        with SQLiteMemoryStore(self.path) as s:
            s.put("a", "b", 7)
            for value in [float("nan"), float("inf"), object()]:
                with self.assertRaises((ValueError, TypeError)):
                    s.put("a", "b", value)
            self.assertEqual(s.get("a", "b").value, 7)
            for ns in ["", " ", None, "a" * 513]:
                with self.assertRaises(ValueError):
                    s.get(ns, "b")
            for limit in [True, 0, 1001, "1"]:
                with self.assertRaises(ValueError):
                    s.list("a", limit=limit)

    def test_threaded_access(self):
        with SQLiteMemoryStore(self.path) as s:
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda i: s.put("a", str(i), i), range(80)))
            self.assertEqual(len(s.list("a")), 80)

    def test_multiple_processes(self):
        with SQLiteMemoryStore(self.path):
            pass
        ctx = multiprocessing.get_context("spawn")
        jobs = [ctx.Process(target=write_worker, args=(str(self.path), i)) for i in range(3)]
        try:
            for job in jobs:
                job.start()
            for job in jobs:
                job.join(30)
                self.assertEqual(job.exitcode, 0)
            with SQLiteMemoryStore(self.path) as s:
                self.assertEqual(len(s.list("workers")), 60)
        finally:
            for job in jobs:
                if job.is_alive():
                    job.terminate()
                    job.join()

    def test_closed_store_and_detached_values(self):
        s = SQLiteMemoryStore(self.path)
        value = {"a": []}
        result = s.put("a", "b", value)
        value["a"].append(1)
        result.value["a"].append(2)
        self.assertEqual(s.get("a", "b").value, {"a": []})
        s.close()
        s.close()
        with self.assertRaises(RuntimeError):
            s.get("a", "b")

if __name__ == "__main__":
    unittest.main()
