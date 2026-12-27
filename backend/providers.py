"""Provider contract. Simulations never invoke a shell, filesystem, or real model."""
import asyncio
from typing import Awaitable, Callable, Protocol

Progress = Callable[[int, str], Awaitable[None]]


class ProviderError(Exception):
    pass


class ProviderAdapter(Protocol):
    def availability(self) -> tuple[bool, str]: ...
    async def execute(self, task: dict, progress: Progress, cancelled: asyncio.Event) -> dict: ...
    async def cancel(self, cancelled: asyncio.Event) -> None: ...


class SimulatedProvider:
    def availability(self):
        return True, 'Local simulation available'

    async def cancel(self, cancelled):
        cancelled.set()

    async def execute(self, task, progress, cancelled):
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
        return {'simulated': True, 'summary': f'Simulated {task["capability"]} task completed: {task["title"]}',
                'capability': task['capability'], 'agent_id': task['agent_id'], 'attempt': task['attempts'],
                'steps': steps, 'files_changed': [], 'note': 'Simulation only; no project files or real providers were used.'}


def provider_availability():
    return [{'id': 'simulated', 'available': True, 'reason': 'Local simulation'},
            *[{'id': name, 'available': False, 'reason': 'Not integrated; unavailable in Phase 2'}
              for name in ('codex', 'claude', 'antigravity', 'freebuff')]]
