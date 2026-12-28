"""Bounded asynchronous Git plumbing; no shell, hooks, global configuration or remote operations."""
import asyncio
import os
from pathlib import Path
import re
import shutil

from fastapi import HTTPException

GIT_LIMIT = 40 * 1024 * 1024


class GitRunner:
    def __init__(self, hooks):
        self.executable = shutil.which('git')
        self.hooks = Path(hooks)

    async def run(self, cwd, *args, input=None, allowed=(0,), env=None):
        if not self.executable:
            raise HTTPException(503, 'Git is not installed or is not on PATH')
        environment = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
        environment.update({'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_ATTR_NOSYSTEM': '1', 'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_NO_LAZY_FETCH': '1', 'GIT_ALLOW_PROTOCOL': '', 'GIT_TERMINAL_PROMPT': '0', 'GCM_INTERACTIVE': 'Never', 'GIT_OPTIONAL_LOCKS': '0', **(env or {})})
        options = ['-c', f'core.hooksPath={self.hooks}', '-c', 'core.longpaths=true', '-c', 'core.fsmonitor=false', '-c', 'gc.auto=0', '-c', 'commit.gpgSign=false', '-c', 'core.autocrlf=false', '-c', 'diff.external=']
        process = await asyncio.create_subprocess_exec(self.executable, *options, *map(str, args), cwd=str(cwd), env=environment,
                                                       stdin=asyncio.subprocess.PIPE if input is not None else asyncio.subprocess.DEVNULL,
                                                       stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)

        async def read(stream):
            data = bytearray()
            while chunk := await stream.read(65536):
                data.extend(chunk)
                if len(data) > GIT_LIMIT:
                    raise HTTPException(413, 'Git output exceeded the safety limit')
            return bytes(data)

        async def write():
            if input is not None:
                try:
                    process.stdin.write(input)
                    await process.stdin.drain()
                except (BrokenPipeError, ConnectionResetError):
                    pass  # Preserve the actual Git stderr when it rejects input early.
                finally:
                    process.stdin.close()

        async def collect():
            _, output, error = await asyncio.gather(write(), read(process.stdout), read(process.stderr))
            return await process.wait(), output, error

        try:
            code, output, error = await asyncio.wait_for(collect(), timeout=30)
        except BaseException as failure:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
            await process.wait()
            if isinstance(failure, TimeoutError):
                raise HTTPException(504, f'Git {args[0]} timed out after 30 seconds') from failure
            raise
        if code not in allowed:
            detail = (error or output).decode('utf-8', 'replace').strip()[:4000]
            raise HTTPException(409, f'Git {args[0]} failed: {detail or f"exit {code}"}')
        return code, output

    async def text(self, cwd, *args, **kwargs):
        return (await self.run(cwd, *args, **kwargs))[1].decode('utf-8', 'replace').strip()

    async def available(self):
        if not self.executable:
            return {'available': False, 'error': 'Git is not installed or is not on PATH'}
        try:
            version = await self.text(self.hooks.parent, '--version')
        except (HTTPException, OSError) as error:
            return {'available': False, 'error': str(error)}
        match = re.search(r'(\d+)\.(\d+)', version)
        supported = bool(match and tuple(map(int, match.groups())) >= (2, 38))
        return {'available': supported, 'version': version, 'error': None if supported else 'Git 2.38+ is required'}
