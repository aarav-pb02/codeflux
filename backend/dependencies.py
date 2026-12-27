from fastapi import HTTPException

from .database import record_event, utcnow


def set_dependencies(db, task_id, project_id, prerequisites):
    if prerequisites and not project_id:
        raise HTTPException(422, 'Dependencies require tasks in the same project')
    for prerequisite in set(prerequisites):
        row = db.execute('SELECT project_id FROM tasks WHERE id=?', (prerequisite,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Prerequisite task not found')
        if row['project_id'] != project_id:
            raise HTTPException(422, 'Dependencies cannot cross project boundaries')
        cycle = db.execute('''WITH RECURSIVE reach(id) AS (
            SELECT depends_on_id FROM task_dependencies WHERE task_id=?
            UNION SELECT d.depends_on_id FROM task_dependencies d JOIN reach r ON d.task_id=r.id)
            SELECT 1 FROM reach WHERE id=?''', (prerequisite, task_id)).fetchone()
        if prerequisite == task_id or cycle:
            raise HTTPException(409, 'Circular task dependencies are not allowed')
    db.execute('DELETE FROM task_dependencies WHERE task_id=?', (task_id,))
    db.executemany('INSERT INTO task_dependencies VALUES (?,?)', [(task_id, item) for item in sorted(set(prerequisites))])


def decorate_dependencies(db, tasks):
    by_id = {task['id']: task for task in tasks}
    for task in tasks:
        task['depends_on'], task['dependencies'] = [], []
    if not by_id:
        return tasks
    rows = db.execute('SELECT d.task_id,t.id,t.title,t.status FROM task_dependencies d JOIN tasks t ON t.id=d.depends_on_id WHERE d.task_id IN (' + ','.join('?' for _ in by_id) + ') ORDER BY t.created_at,t.id', list(by_id))
    for row in rows:
        task = by_id[row['task_id']]
        task['depends_on'].append(row['id'])
        task['dependencies'].append({'id': row['id'], 'title': row['title'], 'status': row['status']})
    return tasks


def propagate_failures(db):
    rows = db.execute('''WITH RECURSIVE failed(id) AS (
        SELECT id FROM tasks WHERE status IN ('failed','cancelled','interrupted')
        UNION SELECT d.task_id FROM task_dependencies d JOIN failed f ON d.depends_on_id=f.id)
        SELECT id,title,project_id FROM tasks WHERE status='queued' AND id IN (SELECT id FROM failed)''').fetchall()
    events = []
    for row in rows:
        error = 'Dependency failed, cancelled or interrupted. Complete prerequisites before manually retrying this task.'
        timestamp = utcnow()
        db.execute("UPDATE tasks SET status='failed', error=?, message='SIMULATED: prerequisite failure', finished_at=?, updated_at=? WHERE id=? AND status='queued'", (error, timestamp, timestamp, row['id']))
        events.append(record_event(db, 'task.dependency_failed', f'SIMULATED: dependency failure: {row["title"]}', row['project_id']))
    return events
