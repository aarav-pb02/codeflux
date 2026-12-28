"""Verified CLI adapters. Models propose public actions; Conflux owns all effects."""
import asyncio
import json
from pathlib import Path
import shutil
import time
from uuid import uuid4
from fastapi import HTTPException
from .agent_protocol import AgentTurn, RealOptions, strict_schema, context_path
from .database import connect, utcnow
from .providers import SimulatedProvider, ProviderError
from .real_process import ProcessRunner, redact
from .safe_files import SafeFiles, editable, version


def command_for(name):
    candidates = ('agy', 'antigravity') if name == 'antigravity' else (name,)
    executable = next((shutil.which(candidate) for candidate in candidates if shutil.which(candidate)), None)
    if not executable: return None
    if Path(executable).suffix.lower() in ('.ps1', '.cmd', '.bat'):
        package = {'codex': '@openai/codex/bin/codex.js', 'claude': '@anthropic-ai/claude-code/cli.js'}.get(name)
        script = Path(executable).parent / 'node_modules' / (package or 'unsupported')
        node = shutil.which('node')
        if package and node and script.is_file():
            return [node, str(script)]
        if name == 'antigravity' and Path(executable).suffix.lower() in ('.cmd', '.bat'):
            return ['cmd.exe', '/d', '/s', '/c', executable]
        return None
    return [executable]


async def inspect_cli(command, args, cwd):
    process = await asyncio.create_subprocess_exec(*command, *args, cwd=str(cwd), stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        output, error = await asyncio.wait_for(process.communicate(), 10)
        if len(output) + len(error) > 262144: raise ProviderError('CLI discovery output exceeded limit')
        return process.returncode, output.decode('utf-8', 'replace'), error.decode('utf-8', 'replace')
    except BaseException:
        if process.returncode is None: process.kill()
        await process.wait(); raise


def authentication_state(name, code, output, error):
    if name == 'codex':
        text = output + error
        if code == 0 and 'Logged in using ChatGPT' in text: return True
        if 'Not logged in' in text: return False
        if code == 0 and 'Logged in' in text:
            raise ProviderError('Codex is authenticated with a mode other than the supported existing ChatGPT session')
    elif name == 'antigravity':
        text = (output + error).lower()
        if code == 0 and ('signed in' in text or 'logged in' in text or '@' in text): return True
        if code == 0: return True
        if code == 1 or 'not signed in' in text or 'not logged in' in text or 'unauthenticated' in text or 'login' in text: return False
    else:
        try:
            value = json.loads(output).get('loggedIn')
            if isinstance(value, bool) and code in (0,1): return value
        except (ValueError, AttributeError): pass
    raise ProviderError(f'Cannot verify {name} authentication (exit {code}): {redact(error or output)[:300]}')


class ProviderRegistry:
    def __init__(self, database, storage):
        self.database, self.storage = database, storage
        self.runner = ProcessRunner(database)
        self.control = storage / 'provider-control'; self.control.mkdir(exist_ok=True)
        self.items = {}; self.checked = 0; self.lock = asyncio.Lock()
        self.simulated = SimulatedProvider()

    def available(self, name):
        return name == 'simulated' or self.items.get(name, {}).get('available', False)

    async def refresh(self, force=False):
        async with self.lock:
            if not force and time.monotonic() - self.checked < 120: return self.list()
            for name in ('codex', 'claude', 'freebuff', 'antigravity'):
                command = command_for(name)
                installed = bool(shutil.which('agy') or shutil.which('antigravity')) if name == 'antigravity' else bool(shutil.which(name))
                item = {'id': name, 'installed': installed, 'authenticated': None, 'available': False, 'status': 'unavailable', 'functional': False, 'reason': 'CLI not installed/on PATH', 'instructions': {'codex': 'Install Codex CLI from OpenAI, then run codex login.', 'claude': 'npm install -g @anthropic-ai/claude-code; claude auth login; claude auth status', 'freebuff': 'Interactive CLI is not a validated bounded headless adapter; unavailable.', 'antigravity': 'Install Google Antigravity CLI (agy), then run agy login and agy login --status.'}[name]}
                if name == 'freebuff':
                    item['reason'] = item['instructions']
                elif command:
                    try:
                        code, help_text, help_err = await inspect_cli(command, ['exec', '--help'] if name == 'codex' else ['--help'], self.control)
                        help_combined = help_text + '\n' + help_err
                        required = ('--ignore-user-config', '--output-schema', '--no-subagents') if name == 'codex' else ('-p', '--output-format', '--json-schema', '--sandbox') if name == 'antigravity' else ('--bare', '--tools', '--json-schema', '--strict-mcp-config')
                        bad_exit = (code not in (0, 2)) if name == 'antigravity' else bool(code)
                        if bad_exit or any(flag not in help_combined for flag in required):
                            item['status'], item['reason'] = 'unsupported', 'Installed CLI lacks required supported safety/structured-output flags; update the CLI'
                        else:
                            auth_cmd = ['login', 'status'] if name == 'codex' else ['login', '--status'] if name == 'antigravity' else ['auth', 'status']
                            code, auth, diagnostic = await inspect_cli(command, auth_cmd, self.control)
                            authenticated = authentication_state(name, code, auth, diagnostic)
                            item.update(authenticated=authenticated, available=authenticated, status='ready' if authenticated else 'unauthenticated', reason='Existing authenticated CLI session; execution not yet verified' if authenticated else 'Run the provider login command in your terminal')
                            item['_command'] = command
                    except Exception as error:
                        item.update(status='unavailable', reason=f'CLI inspection failed: {redact(str(error))[:300]}')
                elif item['installed']:
                    item['reason'] = 'Installed launcher layout unsupported; use official native CLI or supported npm launcher'
                with connect(self.database) as db:
                    row = db.execute('SELECT outcome FROM provider_checks WHERE provider=? ORDER BY checked_at DESC LIMIT 1', (name,)).fetchone()
                item['functional'] = bool(row and row['outcome'] == 'success' and item['available'])
                if item['functional']: item.update(status='functional', reason='Real structured CLI execution succeeded; current login detected')
                self.items[name] = item
            self.checked = time.monotonic()
            return self.list()

    def list(self):
        return [{'id': 'simulated', 'installed': True, 'authenticated': None, 'available': True, 'functional': True, 'status': 'simulated', 'reason': 'Explicit local simulation'}, *[{k: v for k, v in item.items() if not k.startswith('_')} for item in self.items.values()]]

    async def execute(self, task, progress, cancelled, communication=None, context=None, workspace=None):
        name = task['execution_provider']
        if name == 'simulated':
            return await self.simulated.execute(task, progress, cancelled, communication, context, workspace)
        if not self.available(name): raise ProviderError(f'{name}: {self.items.get(name, {}).get("reason", "unavailable")}')
        if not workspace or not communication: raise ProviderError('Real agents require an authorized project repository and bound communication channel')
        options = RealOptions(**task['real_options'])
        adapter = CLIAdapter(name, self.items[name]['_command'], self.runner, self.control)
        try:
            result = await adapter.execute(task, progress, cancelled, communication, context, workspace)
            self.items[name].update(functional=True, status='functional', reason='Real CLI coding execution succeeded')
            return result
        except TimeoutError as error:
            raise ProviderError(f'Real task execution timeout after {options.timeout_seconds}s; work retained') from error


class CLIAdapter:
    def __init__(self, name, command, runner, control):
        self.name, self.command, self.runner, self.control = name, command, runner, control

    def availability(self):
        return bool(self.command), 'Discovered supported CLI; registry owns authentication/functional status'

    async def cancel(self, cancelled):
        cancelled.set()

    async def execute(self, task, progress, cancelled, communication=None, context=None, workspace=None):
        work = asyncio.create_task(execute_real(self, task, RealOptions(**task['real_options']), progress, cancelled, communication, context, workspace))
        stop = asyncio.create_task(cancelled.wait())
        try:
            done, _ = await asyncio.wait([work, stop], return_when=asyncio.FIRST_COMPLETED)
            if stop in done:
                raise asyncio.CancelledError
            return await work
        finally:
            stop.cancel()
            if not work.done(): work.cancel()
            await asyncio.gather(work, stop, return_exceptions=True)

    async def turn(self, prompt, task, number, timeout, progress):
        directory = self.control / uuid4().hex; directory.mkdir()
        schema = strict_schema(); path = directory / 'response-schema.json'; path.write_text(json.dumps(schema), encoding='utf-8')
        stdin_input = prompt
        if self.name == 'codex':
            arguments = ['exec', '--ignore-user-config', '--ephemeral', '--no-subagents', '--sandbox', 'read-only', '--disable', 'shell_tool', '--disable', 'apps', '--json', '--color', 'never', '--skip-git-repo-check', '--output-schema', str(path), '-']
        elif self.name == 'antigravity':
            if len(prompt) > 28000:
                raise ProviderError('Antigravity CLI prompt exceeded 28,000-character argument limit; select fewer context_paths')
            arguments = [f'-p={prompt}', '--output-format=stream-json', f'--json-schema={path}', '--sandbox', '--disable-slash-commands', f'--print-timeout={max(10, int(timeout))}s']
            stdin_input = ''
        else:
            arguments = ['--bare', '-p', '--tools', '', '--disallowedTools', 'mcp__*', '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}', '--setting-sources', '', '--output-format', 'stream-json', '--verbose', '--max-turns', '1', '--json-schema', json.dumps(schema), '--no-session-persistence']
        final = None; usage = 0; finished = False; failure = None
        async def event(value):
            nonlocal final, usage, finished, failure
            kind = value.get('type') or value.get('event')
            # Never emit/store reasoning, tool payloads, raw stderr, credentials or full model streams.
            if kind in ('thread.started', 'turn.started', 'system', 'init') or (kind == 'step_update' and value.get('step_update', {}).get('state') == 'DONE'):
                await progress(min(90, number * 10), f'REAL {self.name}: CLI {kind}; turn {number}')
            if kind == 'item.completed' and value.get('item', {}).get('type') == 'agent_message' and value['item'].get('phase', 'final_answer') == 'final_answer':
                final = value['item'].get('text')
            if kind == 'turn.completed':
                finished = True; usage = int(value.get('usage', {}).get('input_tokens', 0)) + int(value.get('usage', {}).get('output_tokens', 0))
            if kind in ('turn.failed', 'error'): failure = redact(str(value.get('message') or value.get('error') or 'Provider returned an error'))[:1000]
            if self.name == 'claude' and kind == 'result':
                finished = True
                if value.get('is_error'): failure = redact(str(value.get('result', 'Claude execution error')))[:1000]
                final = value.get('structured_output') or value.get('result')
                usage = sum(int(value.get('usage', {}).get(key, 0)) for key in ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'))
            if self.name == 'antigravity' and kind == 'result':
                finished = True
                res_obj = value.get('result') if isinstance(value.get('result'), dict) else value
                status_val = str(res_obj.get('status') or value.get('status') or '').lower()
                if value.get('is_error') or status_val == 'error':
                    failure = redact(str(res_obj.get('error') or res_obj.get('response') or value.get('error') or 'Antigravity execution error'))[:1000]
                final = res_obj.get('structured_output') or value.get('structured_output') or res_obj.get('response') or value.get('response')
                usage_obj = res_obj.get('usage') or value.get('usage') or {}
                usage = sum(int(usage_obj.get(key, 0)) for key in ('input_tokens', 'output_tokens', 'thinking_tokens', 'cache_read_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens')) or int(usage_obj.get('total_tokens', 0))
        try:
            await self.runner.run([*self.command, *arguments], stdin_input, directory, task, number, timeout, event, self.name)
            if failure: raise ProviderError(failure)
            if not finished or final is None: raise ProviderError(f'{self.name} disconnected without a valid final structured response')
            parsed = final
            if isinstance(parsed, str):
                cleaned = parsed.strip()
                if cleaned.startswith('```'):
                    lines = cleaned.splitlines()
                    if len(lines) >= 2 and lines[-1].strip() == '```':
                        cleaned = '\n'.join(lines[1:-1]).strip()
                parsed = json.loads(cleaned)
            response = AgentTurn.model_validate(parsed)
            with connect(self.runner.database) as db:
                db.execute('INSERT INTO provider_checks VALUES (?,?,?,?)', (str(uuid4()), self.name, 'success', utcnow()))
            return response, usage
        except BaseException:
            with connect(self.runner.database) as db:
                db.execute('INSERT INTO provider_checks VALUES (?,?,?,?)', (str(uuid4()), self.name, 'failed', utcnow()))
            raise


async def execute_real(adapter, task, options, progress, cancelled, channel, context, workspace):
    manager = workspace.manager
    files = SafeFiles(manager.workspace(workspace.id)['path'])
    received = []; findings = []; changed = set(); tokens = 0; questions = {}
    with connect(manager.database) as db:
        peers = [dict(row) for row in db.execute('SELECT a.id,a.name,a.provider,a.capabilities FROM agents a JOIN project_agents p ON p.agent_id=a.id WHERE p.project_id=? AND a.provider != ? AND a.enabled=1', (task['project_id'], 'simulated'))]
    with connect(manager.database) as db:
        delegated_records = [dict(row) for row in db.execute('SELECT id,status,result FROM tasks WHERE parent_task_id=?', (task['id'],))]
        prior_workspaces = [dict(row) for row in db.execute('SELECT id FROM workspaces WHERE task_id=? AND attempt<? ORDER BY attempt DESC LIMIT 1', (task['id'],task['attempts']))]
    delegated = [item['id'] for item in delegated_records]
    recovery_files = {}
    for prior in prior_workspaces:
        previous = await manager.snapshot(prior['id'])
        for item in previous['changes'][:8]:
            try:
                editable(item['path'])
                data = await manager.read(prior['id'],item['path'])
                if not data['binary'] and len(data['content'])<=20000: recovery_files[item['path']]=data['content']
            except Exception:
                continue
    started = time.monotonic()
    async with asyncio.timeout(options.timeout_seconds):
        for number in range(1, options.max_turns + 1):
            if cancelled.is_set(): raise asyncio.CancelledError
            for _ in range(20):
                try: message = await channel.receive(0, ['direct', 'broadcast', 'question', 'reply', 'handoff'])
                except TimeoutError: break
                received.append(message)
                if message['type'] == 'question': questions[message['id']] = message
            snapshot = await manager.snapshot(workspace.id)
            paths = options.context_paths or [item['path'] for item in snapshot['files'] if item['size'] <= 20000][:8]
            text_files = {}
            for name in paths:
                try: context_path(name)
                except (ValueError, HTTPException) as error:
                    if options.context_paths: raise ProviderError(f'Unsafe context path: {name}') from error
                    continue
                data = files.read(name)
                if data is not None and len(data) <= 20000:
                    try: text_files[name] = data.decode('utf-8')
                    except UnicodeError: pass
            payload = {'task': {'id': task['id'], 'agent_id': task['agent_id'], 'title': task['title'], 'prompt': task['prompt']}, 'turn': number, 'remaining_turns': options.max_turns-number, 'peers': peers, 'files': text_files, 'file_index': [item['path'] for item in snapshot['files']][:100], 'messages': [{key:m[key] for key in ('id','sender','recipient','type','content','correlation_id')} for m in received[-12:]], 'previous_findings': findings[-3:], 'context': context, 'existing_delegations': delegated_records, 'retained_previous_attempt_files': recovery_files}
            prompt = 'You are a REAL coding agent coordinated by Codeflux. Return only the supplied JSON schema. No tools or shell. Conflux applies files in YOUR isolated worktree; no Git/merge/credential access. Never include private reasoning or secrets. Use concise public summaries. You may message listed project peers, reply using the received question id, or delegate a bounded subtask to a different real peer. NEVER duplicate existing_delegations, including after manual retry; use existing reviews and retained_previous_attempt_files as context and explicitly recreate needed files in your current worktree. Peer files are available only through their messages. For a review, inspect supplied code and report specific findings. Set wait_for_message=true and status=continue when awaiting a reply. Do not claim tests ran: you have no test runner. Each file includes path, action, content. On completion set status=complete, wait_for_message=false. All fields required; use empty arrays for no actions.\n' + json.dumps(payload, ensure_ascii=False)
            if len(prompt) > 80000: raise ProviderError('Relevant context exceeded 80,000-character limit; select fewer context_paths')
            # Snapshot every prospective path before inference so subsequent writes cannot overwrite concurrent edits.
            baseline_versions = {item['path']: version(files.read(item['path'])) for item in snapshot['files']}
            response, used = await adapter.turn(prompt, task, number, max(1, options.timeout_seconds-(time.monotonic()-started)), progress)
            tokens += used
            if used <= 0: raise ProviderError('Provider did not report token usage; refusing unmetered continuation')
            if tokens > options.max_tokens: raise ProviderError(f'Reported token budget exceeded ({tokens}/{options.max_tokens}); no response actions applied')
            # Validate the entire action batch before any effect, including budget and participant scope.
            if len({item.path.casefold() for item in response.files}) != len(response.files): raise ProviderError('Duplicate file paths in provider response')
            peer_ids = {p['id'] for p in peers} - {task['agent_id']}
            for message in response.messages:
                if message.recipient not in peer_ids and message.recipient != 'user': raise ProviderError('Message recipient is not an authorized real project peer')
                if message.type == 'reply' and message.correlation_id not in questions: raise ProviderError('Reply must reference a question actually received by this agent')
                if message.type == 'reply' and questions[message.correlation_id]['sender'] != message.recipient: raise ProviderError('Reply recipient differs from the received question sender')
            if len(delegated)+len(response.delegations) > options.max_delegations: raise ProviderError('Delegation budget exceeded')
            for change in response.files:
                await manager.edit(workspace.id, change.path, change.content, baseline_versions.get(change.path, 'missing'), change.action == 'delete')
                changed.add(change.path)
            for message in response.messages:
                if message.type == 'reply': await channel.reply(questions[message.correlation_id], redact(message.content))
                else: await channel.send(message.recipient, redact(message.content), message.type, message.correlation_id, f'real:{task["id"]}:{task["attempts"]}:{number}:{len(findings)}:{response.messages.index(message)}')
            for delegation in response.delegations:
                if delegation.agent_id not in peer_ids: raise ProviderError('Delegation requires a different real project peer')
                delegated.append(await manager.delegate(task, delegation, options))
            summary = redact(response.summary)
            findings.append(summary)
            await progress(min(95, number*10+5), f'REAL {adapter.name}: {summary[:400]}')
            if response.status == 'complete':
                if response.wait_for_message: raise ProviderError('Completed response cannot also wait for a message')
                contribution = None
                if task['auto_submit'] and changed:
                    committed = await workspace.commit(f'{adapter.name} agent task {task["id"]}')
                    contribution = await workspace.submit(committed['head'])
                await progress(100, f'REAL {adapter.name}: completed')
                return {'simulated': False, 'provider': adapter.name, 'summary': summary, 'workspace_id': workspace.id, 'files_changed': sorted(changed), 'contribution_id': contribution['id'] if contribution else None, 'received_message_ids': [m['id'] for m in received], 'delegated_task_ids': delegated, 'turns': number, 'reported_tokens': tokens, 'tests_executed': False}
            if response.wait_for_message:
                try:
                    message = await channel.receive(options.response_timeout, ['direct','broadcast','question','reply','handoff'])
                    received.append(message)
                    if message['type'] == 'question': questions[message['id']] = message
                except TimeoutError as error: raise ProviderError(f'Real-agent response timeout after {options.response_timeout}s; manual retry required') from error
        raise ProviderError(f'Real-agent turn limit reached ({options.max_turns}); work retained')
