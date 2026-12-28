"""Bounded file capabilities; no traversal, Git internals, reparse points or hardlinks."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import stat

from fastapi import HTTPException

MAX_FILE = 1024 * 1024
MAX_FILES = 2048
MAX_TOTAL = 32 * 1024 * 1024


def unsafe(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def no_links(path):
    path = Path(path).absolute()
    for component in [*reversed(path.parents), path]:
        if component.exists() or component.is_symlink():
            if unsafe(component.lstat()):
                raise HTTPException(403, 'Symlinks, junctions and reparse points are not allowed')
    return path


def relative_path(value):
    if not value or len(value) > 220 or '\\' in value or re.search(r'[<>:"|?*\x00-\x1f]', value):
        raise HTTPException(422, 'Use a portable relative file path with / separators')
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in ('', '.', '..') for part in value.split('/')):
        raise HTTPException(403, 'Absolute paths and path traversal are not allowed')
    reserved = {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1, 10)), *(f'lpt{i}' for i in range(1, 10))}
    for part in path.parts:
        if part.lower() == '.git' or part.rstrip(' .') != part or part.split('.')[0].lower() in reserved:
            raise HTTPException(403, 'Git internals and unsafe platform filenames are not accessible')
    return path


def editable(value):
    path = relative_path(value)
    name = path.name.lower()
    if name in ('.gitattributes', '.gitmodules', '.gitconfig', 'id_rsa', 'id_ed25519') or (name.startswith('.env') and name != '.env.example') or name.endswith(('.pem', '.key')):
        raise HTTPException(403, 'Git execution configuration and sensitive files cannot be changed by agents')
    return path


def version(data):
    return hashlib.sha256(data).hexdigest() if data is not None else 'missing'


class SafeFiles:
    def __init__(self, root):
        self.root = no_links(root)

    @contextmanager
    def parent(self, name, create=False):
        parts = relative_path(name).parts
        handles = []
        directory = self.root
        descriptor = None
        try:
            if os.name != 'nt':
                descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            for part in ('', *parts[:-1]):
                if part:
                    directory = directory / part
                    if create and not directory.exists():
                        if os.name == 'nt':
                            directory.mkdir()
                        else:
                            os.mkdir(part, dir_fd=descriptor)
                    no_links(directory)
                    if os.name != 'nt':
                        child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
                        os.close(descriptor); descriptor = child
                if os.name == 'nt':
                    # Deny directory rename/deletion while a file operation is in flight.
                    import ctypes
                    from ctypes import wintypes
                    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
                    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
                    kernel.CreateFileW.restype = wintypes.HANDLE
                    handle = kernel.CreateFileW(str(directory), 0x80, 3, None, 3, 0x02200000, None)
                    if handle == wintypes.HANDLE(-1).value:
                        raise HTTPException(409, 'Cannot lock the workspace directory for safe file access')
                    handles.append(handle)
                    no_links(directory)
            yield directory, descriptor, parts[-1]
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if handles:
                import ctypes
                from ctypes import wintypes
                close = ctypes.windll.kernel32.CloseHandle
                close.argtypes = [wintypes.HANDLE]
                for handle in reversed(handles):
                    close(handle)

    def _open(self, directory, descriptor, leaf, flags):
        path = directory / leaf
        if path.exists() or path.is_symlink():
            if unsafe(path.lstat()):
                raise HTTPException(403, 'Symlink or reparse-point access is blocked')
        flags |= getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NONBLOCK', 0)
        fd = os.open(path if os.name == 'nt' else leaf, flags, 0o600, **({} if os.name == 'nt' else {'dir_fd': descriptor}))
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_FILE:
                raise HTTPException(403, 'Only bounded regular files without hardlinks are accessible')
            if os.name == 'nt':
                import ctypes
                import msvcrt
                from ctypes import wintypes
                function = ctypes.windll.kernel32.GetFinalPathNameByHandleW
                function.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
                buffer = ctypes.create_unicode_buffer(32768)
                size = function(msvcrt.get_osfhandle(fd), buffer, len(buffer), 0)
                actual = buffer.value.removeprefix('\\\\?\\')
                if not size or size >= len(buffer) or os.path.normcase(actual) != os.path.normcase(str(path)):
                    raise HTTPException(403, 'Opened file does not match the authorized workspace path')
            return fd
        except BaseException:
            os.close(fd)
            raise

    def read(self, name):
        try:
            with self.parent(name) as (directory, descriptor, leaf):
                fd = self._open(directory, descriptor, leaf, os.O_RDONLY)
                with os.fdopen(fd, 'rb') as file:
                    data = file.read(MAX_FILE + 1)
                    if len(data) > MAX_FILE:
                        raise HTTPException(413, 'File exceeds the 1 MiB limit')
                    return data
        except FileNotFoundError:
            return None

    def write(self, name, data, expected):
        editable(name)
        if len(data) > MAX_FILE:
            raise HTTPException(413, 'File exceeds the 1 MiB limit')
        with self.parent(name, create=True) as (directory, descriptor, leaf):
            created = False
            try:
                fd = self._open(directory, descriptor, leaf, os.O_RDWR)
            except FileNotFoundError:
                if expected != 'missing':
                    raise HTTPException(409, 'File changed since it was read')
                fd = self._open(directory, descriptor, leaf, os.O_RDWR | os.O_CREAT | os.O_EXCL)
                created = True
            with os.fdopen(fd, 'r+b') as file:
                original = file.read(MAX_FILE + 1)
                if version(None if created else original) != expected:
                    raise HTTPException(409, 'File changed since it was read; reload before saving')
                file.seek(0); file.write(data); file.truncate(); file.flush(); os.fsync(file.fileno())

    def delete(self, name, expected):
        editable(name)
        with self.parent(name) as (directory, descriptor, leaf):
            fd = self._open(directory, descriptor, leaf, os.O_RDONLY)
            with os.fdopen(fd, 'rb') as file:
                if version(file.read(MAX_FILE + 1)) != expected:
                    raise HTTPException(409, 'File changed since it was read')
            os.unlink(directory / leaf if os.name == 'nt' else leaf, **({} if os.name == 'nt' else {'dir_fd': descriptor}))

    def snapshot(self):
        result, total = {}, 0
        for directory, folders, files in os.walk(self.root, followlinks=False):
            folders[:] = sorted(folder for folder in folders if folder != '.git')
            for entry in [*folders, *files]:
                if entry == '.git':
                    continue
                info = (Path(directory) / entry).lstat()
                if unsafe(info):
                    raise HTTPException(403, 'Unsafe symlink, junction or reparse point in workspace')
            for leaf in sorted(files):
                if leaf == '.git':
                    continue
                name = (Path(directory) / leaf).relative_to(self.root).as_posix()
                result[name] = self.read(name)
                total += len(result[name] or b'')
                if len(result) > MAX_FILES or total > MAX_TOTAL:
                    raise HTTPException(413, 'Workspace exceeds the 2048-file / 32 MiB safety limit')
        return result
