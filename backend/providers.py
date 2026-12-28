"""Simulated provider using bounded project messaging and assigned file capabilities."""
import asyncio
import json
from typing import Awaitable, Callable, Protocol
from .collaboration import execute_collaboration

Progress = Callable[[int, str], Awaitable[None]]


class ProviderError(Exception):
    pass


class ProviderAdapter(Protocol):
    def availability(self) -> tuple[bool, str]: ...
    async def execute(self, task: dict, progress: Progress, cancelled: asyncio.Event, communication=None, context=None, workspace=None) -> dict: ...
    async def cancel(self, cancelled: asyncio.Event) -> None: ...


class SimulatedProvider:
    def availability(self):
        return True, 'Local simulation available'

    async def cancel(self, cancelled):
        cancelled.set()

    async def execute(self, task, progress, cancelled, communication=None, context=None, workspace=None):
        received = []

        async def receive_instructions():
            if communication is None:
                return
            while len(received) < 20:
                try:
                    message = await communication.receive(0, ['direct', 'broadcast', 'question'])
                except TimeoutError:
                    break
                received.append({'id': message['id'], 'sender': message['sender'], 'content': message['content'][:500]})
                if message['type'] == 'question':
                    await communication.reply(message, f'SIMULATED: received your question; this task will apply: {message["content"][:300]}')

        # Contract questions are handled by their dedicated workflow, not by generic acknowledgments.
        if task.get('workflow', 'standard') == 'standard':
            await receive_instructions()
        try:
            extra = await execute_collaboration(task, communication, context or {}, cancelled, progress)
        except TimeoutError as error:
            raise ProviderError(f'Communication timeout: {error}') from error
        changed_files = []
        if workspace is not None:
            from .workspace_demo import CALCULATOR
            files = {item['path']: item for item in task.get('file_changes', [])}
            if task['workflow'] == 'calculator_backend':
                files.update({'backend/contract.json': {'content': json.dumps(extra['contract'], indent=2)}, 'backend/calculator.py': {'content': CALCULATOR}})
            elif task['workflow'] == 'calculator_frontend':
                files.update({'frontend/client.json': {'content': json.dumps(extra, indent=2)}, 'frontend/index.html': {'content': f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Calculator workspace demo</title><h1>Calculator</h1><p>Contract endpoint: {extra["used_contract"]["endpoint"]}</p></html>\n'}})
            for path, change in files.items():
                if cancelled.is_set():
                    raise asyncio.CancelledError
                await workspace.write(path, change.get('content', ''), change.get('action') == 'delete')
                changed_files.append(path)
        steps = ['Inspecting simulated requirements', 'Preparing simulated approach',
                 'Simulating implementation', 'Checking simulated output', 'Finalizing simulated result']
        for index, step in enumerate(steps, 1):
            try:
                await asyncio.wait_for(cancelled.wait(), timeout=task['duration_seconds'] / len(steps))
                raise asyncio.CancelledError
            except asyncio.TimeoutError:
                pass
            if cancelled.is_set():
                raise asyncio.CancelledError
            if index == 3 and (task['failure_mode'] == 'always' or (task['failure_mode'] == 'once' and task['attempts'] == 1)):
                raise ProviderError('Controlled simulated provider failure at 60%')
            await progress(index * 20, f'SIMULATED: {step}')
            await receive_instructions()
        summary = f'Simulated {task["capability"]} task completed: {task["title"]}'
        if received:
            summary += f' | Applied received instruction: {received[-1]["content"][:160]}'
        contribution = None
        if workspace is not None and task.get('auto_submit') and changed_files:
            if cancelled.is_set():
                raise asyncio.CancelledError
            committed = await workspace.commit(f'Simulated {task["capability"]} task {task["id"]}\n')
            contribution = await workspace.submit(committed['head'])
        return {'simulated': True, 'summary': summary,
                'capability': task['capability'], 'agent_id': task['agent_id'], 'attempt': task['attempts'],
                'steps': steps, 'files_changed': changed_files, 'workspace_id': workspace.id if workspace else None, 'contribution_id': contribution['id'] if contribution else None, 'received_messages': received,
                'context_keys': [entry['key'] for entry in (context or {}).get('entries', [])],
                'handoff_message_ids': [message['id'] for message in (context or {}).get('handoffs', [])],
                'note': 'Simulated agent; actual assigned-worktree files changed.' if changed_files else 'Simulation only; no files changed.', **extra}


def provider_availability():
    return [{'id': 'simulated', 'available': True, 'reason': 'Local simulation'},
            *[{'id': name, 'available': False, 'reason': 'Not integrated; unavailable in Phase 4'}
              for name in ('codex', 'claude', 'antigravity', 'freebuff')]]
