"""Provider contract. Simulations never invoke a shell, filesystem, or real model."""
import asyncio
from typing import Awaitable, Callable, Protocol
from .collaboration import execute_collaboration

Progress = Callable[[int, str], Awaitable[None]]


class ProviderError(Exception):
    pass


class ProviderAdapter(Protocol):
    def availability(self) -> tuple[bool, str]: ...
    async def execute(self, task: dict, progress: Progress, cancelled: asyncio.Event, communication=None, context=None) -> dict: ...
    async def cancel(self, cancelled: asyncio.Event) -> None: ...


class SimulatedProvider:
    def availability(self):
        return True, 'Local simulation available'

    async def cancel(self, cancelled):
        cancelled.set()

    async def execute(self, task, progress, cancelled, communication=None, context=None):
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
        return {'simulated': True, 'summary': summary,
                'capability': task['capability'], 'agent_id': task['agent_id'], 'attempt': task['attempts'],
                'steps': steps, 'files_changed': [], 'received_messages': received,
                'context_keys': [entry['key'] for entry in (context or {}).get('entries', [])],
                'handoff_message_ids': [message['id'] for message in (context or {}).get('handoffs', [])],
                'note': 'Simulation only; no project files or real providers were used.', **extra}


def provider_availability():
    return [{'id': 'simulated', 'available': True, 'reason': 'Local simulation'},
            *[{'id': name, 'available': False, 'reason': 'Not integrated; unavailable in Phase 3'}
              for name in ('codex', 'claude', 'antigravity', 'freebuff')]]
