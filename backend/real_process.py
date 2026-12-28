"""Async process-tree lifecycle and public event auditing. Never persist raw CLI output."""
import asyncio
import ctypes
import json
import os
from pathlib import Path
import re
import signal
import sys
from uuid import uuid4
from .database import connect, utcnow
from .providers import ProviderError


def redact(text):
    text = re.sub(r'(?i)\b(bearer\s+|(?:sk-|sk-ant-)[a-z0-9_-]{8,})\S*', '[REDACTED]', str(text))
    text = re.sub(r'''(?i)((?:["']?(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret)["']?)\s*[=:]\s*["']?)[^\s,}"']+''', r'\1[REDACTED]', text)
    return re.sub(r'[A-Za-z0-9_-]{40,}', '[REDACTED]', text)


class WindowsJob:
    def __init__(self, pid):
        from ctypes import wintypes as w
        class Basic(ctypes.Structure):
            _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64), ('flags', w.DWORD), ('min', ctypes.c_size_t), ('max', ctypes.c_size_t), ('active', w.DWORD), ('affinity', ctypes.c_size_t), ('priority', w.DWORD), ('scheduling', w.DWORD)]
        class IO(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in ('read_ops', 'write_ops', 'other_ops', 'read_bytes', 'write_bytes', 'other_bytes')]
        class Extended(ctypes.Structure):
            _fields_ = [('basic', Basic), ('io', IO), ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t), ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]; kernel.CreateJobObjectW.restype = w.HANDLE
        kernel.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
        kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]; kernel.OpenProcess.restype = w.HANDLE
        kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        kernel.CloseHandle.argtypes = [w.HANDLE]
        self.kernel, self.handle = kernel, kernel.CreateJobObjectW(None, None)
        info = Extended(); info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        process = kernel.OpenProcess(0x100 | 0x1 | 0x1000, False, pid)
        try:
            if not self.handle or not process or not kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)) or not kernel.AssignProcessToJobObject(self.handle, process):
                self.close()
                raise ProviderError(f'Cannot contain CLI process in a Windows Job: {ctypes.get_last_error()}')
        finally:
            if process: kernel.CloseHandle(process)

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle); self.handle = None


class ProcessRunner:
    def __init__(self, database):
        self.database = database

    async def run(self, command, prompt, cwd, task, turn, timeout, on_event, provider):
        identity = str(uuid4())
        environment = {k: v for k, v in os.environ.items() if k not in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'CODEX_ACCESS_TOKEN') and not k.startswith(('GIT_', 'CODEFLUX_'))}
        environment['PYTHONIOENCODING'] = 'utf-8'
        process = await asyncio.create_subprocess_exec(sys.executable, str(Path(__file__).with_name('process_worker.py')), cwd=str(cwd), env=environment,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, limit=262144,
            start_new_session=os.name != 'nt')
        job = None; state = 'failed'; error_text = ''; total = 0
        try:
            if os.name == 'nt': job = WindowsJob(process.pid)
            with connect(self.database) as db:
                db.execute('INSERT INTO provider_runs (id,task_id,attempt,turn,provider,pid,status,started_at) VALUES (?,?,?,?,?,?,?,?)', (identity, task['id'], task['attempts'], turn, provider, process.pid, 'running', utcnow()))
            # Worker cannot launch a provider before containment and durable ownership are established.
            process.stdin.write((json.dumps({'command': command, 'input': prompt}) + '\n').encode())
            await process.stdin.drain()

            async def stdout():
                nonlocal total
                while line := await process.stdout.readline():
                    total += len(line)
                    if total > 2 * 1024 * 1024: raise ProviderError('Provider output exceeded 2 MiB limit')
                    try: event = json.loads(line)
                    except (ValueError, UnicodeError): continue
                    if isinstance(event, dict): await on_event(event)

            async def stderr():
                nonlocal error_text, total
                while data := await process.stderr.read(4096):
                    total += len(data)
                    if total > 2 * 1024 * 1024: raise ProviderError('Provider output exceeded 2 MiB limit')
                    error_text = (error_text + data.decode('utf-8', 'replace'))[:4000]
            async def collect():
                async def watch():
                    code = await process.wait()
                    if code:
                        raise ProviderError(f'{provider} process disconnected/exited ({code}): {redact(error_text.strip()) or "manual retry required"}')
                jobs = [asyncio.create_task(stdout()), asyncio.create_task(stderr()), asyncio.create_task(watch())]
                try:
                    await asyncio.gather(*jobs)
                finally:
                    for job_task in jobs: job_task.cancel()
                    await asyncio.gather(*jobs, return_exceptions=True)
                return await process.wait()
            try: code = await asyncio.wait_for(collect(), timeout)
            except TimeoutError as error: raise ProviderError(f'{provider} execution timeout after {timeout:.0f}s; work retained') from error
            if code != 0:
                raise ProviderError(f'{provider} disconnected/exited ({code}): {redact(error_text.strip()) or "No final response; manual retry required"}')
            state = 'completed'
        except asyncio.CancelledError:
            state = 'cancelled'; raise
        finally:
            if job: job.close()
            elif process.returncode is None:
                try:
                    if os.name == 'nt': process.kill()
                    else: os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError: pass
            if not process.stdin.is_closing(): process.stdin.close()
            await process.wait()
            with connect(self.database) as db:
                db.execute('UPDATE provider_runs SET status=?,finished_at=? WHERE id=?', (state, utcnow(), identity))
