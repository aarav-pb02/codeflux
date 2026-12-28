"""SQLite persistence. Connections are short-lived and transactions are atomic."""
import sqlite3
import json
import os
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone


@contextmanager
def connect(path: Path):
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.execute('PRAGMA journal_mode = WAL')
        if db.execute('PRAGMA user_version').fetchone()[0] > 5:
            raise RuntimeError('Database schema is newer than this version of Conflux')
        db.execute('BEGIN IMMEDIATE')
        db.execute('''CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
            prompt TEXT NOT NULL, status TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''')
        db.execute('''CREATE TABLE IF NOT EXISTS activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL,
            project_id TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL)''')
        db.execute('''CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, provider TEXT NOT NULL,
            capabilities TEXT NOT NULL, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
            status TEXT NOT NULL CHECK(status IN ('idle','working','blocked','failed','disabled')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''')
        db.execute('''CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            title TEXT NOT NULL, prompt TEXT NOT NULL, capability TEXT NOT NULL,
            requested_agent_id TEXT REFERENCES agents(id), agent_id TEXT REFERENCES agents(id),
            status TEXT NOT NULL CHECK(status IN ('queued','running','completed','failed','cancelled','interrupted')),
            progress INTEGER NOT NULL DEFAULT 0 CHECK(progress BETWEEN 0 AND 100),
            message TEXT NOT NULL DEFAULT '', result TEXT, error TEXT,
            attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL,
            duration_seconds REAL NOT NULL, failure_mode TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL, started_at TEXT, finished_at TEXT)''')
        db.execute('''CREATE TABLE IF NOT EXISTS task_attempts (
            task_id TEXT NOT NULL REFERENCES tasks(id), attempt INTEGER NOT NULL,
            agent_id TEXT NOT NULL REFERENCES agents(id), status TEXT NOT NULL,
            started_at TEXT NOT NULL, finished_at TEXT, result TEXT, error TEXT,
            PRIMARY KEY(task_id, attempt))''')
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_running_task_per_agent ON tasks(agent_id) WHERE status='running'")
        db.execute('CREATE INDEX IF NOT EXISTS tasks_queue ON tasks(status, created_at)')
        for agent_id, name, capability in [('nova', 'Nova', 'frontend'), ('atlas', 'Atlas', 'backend'), ('iris', 'Iris', 'database'), ('pulse', 'Pulse', 'testing')]:
            timestamp = utcnow()
            db.execute('INSERT OR IGNORE INTO agents VALUES (?, ?, ?, ?, 1, ?, ?, ?)',
                       (agent_id, name, 'simulated', json.dumps([capability]), 'idle', timestamp, timestamp))
        columns = {row['name'] for row in db.execute('PRAGMA table_info(tasks)')}
        if 'workflow' not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN workflow TEXT NOT NULL DEFAULT 'standard'")
        if 'collaboration' not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN collaboration TEXT NOT NULL DEFAULT '{}'")
        db.execute('''CREATE TABLE IF NOT EXISTS project_agents (
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            agent_id TEXT NOT NULL REFERENCES agents(id), PRIMARY KEY(project_id, agent_id))''')
        db.execute('''CREATE TABLE IF NOT EXISTS messages (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE,
            project_id TEXT NOT NULL, sender TEXT NOT NULL, recipient TEXT,
            type TEXT NOT NULL, content TEXT NOT NULL, timestamp TEXT NOT NULL,
            correlation_id TEXT NOT NULL, idempotency_key TEXT,
            UNIQUE(project_id, sender, idempotency_key))''')
        db.execute('''CREATE TABLE IF NOT EXISTS message_deliveries (
            message_id TEXT NOT NULL REFERENCES messages(id), agent_id TEXT NOT NULL,
            delivered_at TEXT, consumed_at TEXT, PRIMARY KEY(message_id, agent_id))''')
        db.execute('CREATE INDEX IF NOT EXISTS project_messages ON messages(project_id, sequence)')
        db.execute('CREATE INDEX IF NOT EXISTS inbox_messages ON message_deliveries(agent_id, consumed_at, delivered_at)')
        db.execute('''CREATE TABLE IF NOT EXISTS agent_waits (
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            agent_id TEXT NOT NULL, task_id TEXT REFERENCES tasks(id), correlation_id TEXT,
            started_at TEXT NOT NULL, timeout_seconds REAL NOT NULL,
            PRIMARY KEY(project_id, agent_id))''')
        db.execute('''CREATE TABLE IF NOT EXISTS project_context (
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            key TEXT NOT NULL, kind TEXT NOT NULL, summary TEXT NOT NULL, value TEXT NOT NULL,
            capabilities TEXT NOT NULL, source_task_id TEXT REFERENCES tasks(id), updated_at TEXT NOT NULL,
            PRIMARY KEY(project_id, key))''')
        db.execute('''CREATE TABLE IF NOT EXISTS task_dependencies (
            task_id TEXT NOT NULL REFERENCES tasks(id), depends_on_id TEXT NOT NULL REFERENCES tasks(id),
            PRIMARY KEY(task_id, depends_on_id), CHECK(task_id != depends_on_id))''')
        if 'file_changes' not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN file_changes TEXT NOT NULL DEFAULT '[]'")
        if 'auto_submit' not in columns:
            db.execute('ALTER TABLE tasks ADD COLUMN auto_submit INTEGER NOT NULL DEFAULT 0')
        db.execute('''CREATE TABLE IF NOT EXISTS repositories (
            id TEXT PRIMARY KEY, project_id TEXT NOT NULL UNIQUE REFERENCES projects(id),
            path TEXT NOT NULL, git_dir TEXT NOT NULL, base_branch TEXT NOT NULL,
            integration_branch TEXT NOT NULL, initial_head TEXT NOT NULL, is_demo INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL)''')
        db.execute('''CREATE TABLE IF NOT EXISTS workspaces (
            id TEXT PRIMARY KEY, repository_id TEXT NOT NULL REFERENCES repositories(id),
            task_id TEXT NOT NULL REFERENCES tasks(id), agent_id TEXT NOT NULL REFERENCES agents(id),
            attempt INTEGER NOT NULL, path TEXT NOT NULL UNIQUE, branch TEXT NOT NULL UNIQUE,
            base_head TEXT NOT NULL, head TEXT NOT NULL, status TEXT NOT NULL, error TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(task_id,attempt))''')
        db.execute('''CREATE TABLE IF NOT EXISTS contributions (
            id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id),
            source_head TEXT NOT NULL, target_head TEXT NOT NULL, status TEXT NOT NULL,
            review_note TEXT NOT NULL DEFAULT '', merge_commit TEXT, error TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''')
        if 'execution_provider' not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN execution_provider TEXT NOT NULL DEFAULT 'simulated'")
        if 'real_options' not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN real_options TEXT NOT NULL DEFAULT '{}'")
        if 'parent_task_id' not in columns:
            db.execute('ALTER TABLE tasks ADD COLUMN parent_task_id TEXT REFERENCES tasks(id)')
        db.execute('''CREATE TABLE IF NOT EXISTS provider_runs (
            id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), attempt INTEGER NOT NULL,
            turn INTEGER NOT NULL, provider TEXT NOT NULL, pid INTEGER NOT NULL, status TEXT NOT NULL,
            started_at TEXT NOT NULL, finished_at TEXT)''')
        db.execute('''CREATE TABLE IF NOT EXISTS provider_checks (
            id TEXT PRIMARY KEY, provider TEXT NOT NULL, outcome TEXT NOT NULL, checked_at TEXT NOT NULL)''')
        db.execute('PRAGMA user_version = 5')


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def record_event(db, kind, message, project_id=''):
    timestamp = utcnow()
    cursor = db.execute('INSERT INTO activity (type, project_id, message, created_at) VALUES (?, ?, ?, ?)',
                        (kind, project_id or '', message, timestamp))
    return dict(id=cursor.lastrowid, type=kind, project_id=project_id or '', message=message, created_at=timestamp)


@contextmanager
def engine_lease(path: Path):
    """One local engine owns recovery/dispatch for this database, including on Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.with_suffix('.engine.lock').open('a+b')
    try:
        if os.name == 'nt':
            import msvcrt
            if handle.tell() == 0:
                handle.write(b'0'); handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise RuntimeError('Another Conflux engine already owns this database. Use one server worker.') from error
        else:
            import fcntl
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise RuntimeError('Another Conflux engine already owns this database. Use one server worker.') from error
        yield
    finally:
        handle.close()
