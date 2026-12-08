"""Several processes write to one project at the same time (OI-16, threat T9).

The workers are real operating-system processes, because that is how several AI tools
use the memory in practice. Nothing may be lost, duplicated or left half-written.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from ai_devmemory.doctor import run_checks
from ai_devmemory.service import MemoryService
from tests.conftest import connection_of

WORKERS = 4
PER_WORKER = 20

ADD_WORKER = """
import sys
from pathlib import Path
from ai_devmemory import projects
from ai_devmemory.service import MemoryService

home, worker, count = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
connection = projects.open_project(home, "demo")
service = MemoryService(connection, actor=f"worker-{worker}")
for number in range(count):
    entry = service.add_entry("note", f"worker {worker} note {number}", "synthetic")
    service.update_entry(entry.id, status="archived")
connection.close()
"""

TAG_WORKER = """
import sys
from pathlib import Path
from ai_devmemory import projects
from ai_devmemory.service import MemoryService

home, worker, count, entry_id = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4]
connection = projects.open_project(home, "demo")
service = MemoryService(connection, actor=f"worker-{worker}")
for number in range(count):
    service.update_entry(entry_id, add_tags=[f"w{worker}-{number}"])
connection.close()
"""


def run_workers(script: str, home: Path, count: int, *extra: str) -> None:
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", script, str(home), str(worker), str(count), *extra],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for worker in range(WORKERS)
    ]
    for process in processes:
        _, stderr = process.communicate(timeout=180)
        assert process.returncode == 0, stderr


def test_parallel_writers_lose_nothing(service: MemoryService, home: Path) -> None:
    run_workers(ADD_WORKER, home, PER_WORKER)

    db = connection_of(service)
    total = WORKERS * PER_WORKER
    assert db.execute("SELECT count(*) FROM entry").fetchone()[0] == total
    assert db.execute("SELECT count(DISTINCT title) FROM entry").fetchone()[0] == total
    assert db.execute("SELECT count(*) FROM entry WHERE version = 2").fetchone()[0] == total
    assert db.execute("SELECT count(*) FROM entry_revision").fetchone()[0] == 2 * total
    assert db.execute("SELECT count(*) FROM event_log").fetchone()[0] == 2 * total + 1
    per_actor = db.execute("SELECT author, count(*) FROM entry GROUP BY author").fetchall()
    assert sorted(tuple(row) for row in per_actor) == [
        (f"worker-{worker}", PER_WORKER) for worker in range(WORKERS)
    ]
    assert all(check.ok for check in run_checks(db))
    assert len(service.search("synthetic", limit=1000)) == total  # the index kept up as well


def test_parallel_updates_of_one_entry_are_serialised(service: MemoryService, home: Path) -> None:
    entry = service.add_entry("note", "Shared entry")
    per_worker = 5
    run_workers(TAG_WORKER, home, per_worker, entry.id)

    final = service.get_entry(entry.id)
    updates = WORKERS * per_worker
    assert final.version == 1 + updates
    assert len(final.tags) == updates  # no update overwrote another one
    versions = [row["version"] for row in service.history(entry.id)]
    assert versions == list(range(1, updates + 2))
    assert all(check.ok for check in run_checks(connection_of(service)))
