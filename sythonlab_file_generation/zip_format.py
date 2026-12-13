"""ZIP archives: files of any other format (or of no format at all) in a single file."""
import io
import os
import posixpath
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from .blocks import Directory, Entry
from .files import GeneratedFile, safe_filename

_COMPRESSION = {'deflated': zipfile.ZIP_DEFLATED, 'stored': zipfile.ZIP_STORED}


def _own_name(content: Any) -> Optional[str]:
    """The name a file brings: a generated file's, a path's or an open file's."""
    if isinstance(content, GeneratedFile):
        return content.filename
    if hasattr(content, 'build') and hasattr(content, 'full_filename'):
        return content.full_filename
    if isinstance(content, os.PathLike):
        return os.path.basename(os.fspath(content))
    name = getattr(content, 'name', None)
    return os.path.basename(name) if isinstance(name, str) and name else None


def _bytes_of(content: Any) -> bytes:
    if isinstance(content, GeneratedFile):
        return content.content
    if hasattr(content, 'build') and hasattr(content, 'full_filename'):
        return content.build().content
    if isinstance(content, (bytes, bytearray, memoryview)):
        return bytes(content)
    if isinstance(content, str):
        return content.encode('utf-8')
    if isinstance(content, os.PathLike):
        with open(content, 'rb') as file:
            return file.read()
    if hasattr(content, 'read'):
        data = content.read()
        return data.encode('utf-8') if isinstance(data, str) else bytes(data)
    raise TypeError(f'A file of an archive is bytes, a text, a generated file, a path or an open file, not {content!r}')


def _path_in_archive(name: str) -> str:
    """The name as a path of the archive: `/` separates folders, every part is a safe name, none goes up."""
    parts = [part for part in str(name).replace('\\', '/').split('/') if part and part != '.']
    if not parts or '..' in parts:
        raise ValueError(f'{name!r} is not a valid name for a file of an archive')
    return '/'.join(safe_filename(part) for part in parts)


def _entries_of(directory: Directory) -> List[Entry]:
    """The files of a folder, in order, as entries that keep their place under the name of the directory."""
    root = Path(directory.path)
    if not root.is_dir():
        raise NotADirectoryError(f'{str(root)!r} is not a folder')
    prefix = str(directory.name or '').strip('/')
    return [Entry(file, f'{prefix}/{file.relative_to(root).as_posix()}' if prefix else file.relative_to(root).as_posix())
            for file in sorted(root.rglob('*')) if file.is_file()]


def _unique(path: str, taken: Set[str]) -> str:
    """`path`, or `name (2).ext`, `name (3).ext`... when another file already has it."""
    if path not in taken:
        return path
    folder, base = posixpath.split(path)
    stem, extension = posixpath.splitext(base)
    number = 2
    while True:
        candidate = posixpath.join(folder, f'{stem} ({number}){extension}')
        if candidate not in taken:
            return candidate
        number += 1


def write(blocks: Iterable[Any], title: Optional[str], filename: str, options: Dict[str, Any]) -> GeneratedFile:
    """
    The writer of the 'zip' format: the `Entry` blocks (one file each) and the `Directory` blocks (all the files of a folder). Options: `compression` ('deflated', the default,
    or 'stored' for files that are already compressed), `compresslevel` (0-9 for 'deflated', None for the default) and
    `duplicates` ('rename', the default, writes the second `a.txt` as `a (2).txt`; 'error' raises `ValueError`) and
    `allow_empty` (False: an archive with no files is a `ValueError`, True writes an empty one).
    """
    compression = options.pop('compression', 'deflated')
    compresslevel = options.pop('compresslevel', None)
    duplicates = options.pop('duplicates', 'rename')
    allow_empty = options.pop('allow_empty', False)
    if options:
        raise TypeError(f"Unknown options for a ZIP file: {', '.join(sorted(options))}")
    if compression not in _COMPRESSION:
        raise ValueError(f"compression must be 'deflated' or 'stored', not {compression!r}")
    if duplicates not in ('rename', 'error'):
        raise ValueError(f"duplicates must be 'rename' or 'error', not {duplicates!r}")

    entries: List[Entry] = []
    for block in blocks:
        if isinstance(block, Entry):
            entries.append(block)
        elif isinstance(block, Directory):
            entries.extend(_entries_of(block))
        else:
            raise TypeError(f'A ZIP file is made of Entry and Directory blocks, it cannot show {block!r}')
    if not entries and not allow_empty:
        raise ValueError('A ZIP file needs content: an Entry or a Directory with files (or allow_empty=True)')

    taken: Set[str] = set()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=_COMPRESSION[compression], compresslevel=compresslevel) as archive:
        for entry in entries:
            name = entry.name if entry.name is not None else _own_name(entry.content)
            if not name:
                raise ValueError(f'The file {entry.content!r} has no name: give the Entry a name')
            path = _path_in_archive(name)
            if path in taken and duplicates == 'error':
                raise ValueError(f'The archive already has a file named {path!r}')
            path = _unique(path, taken)
            taken.add(path)
            archive.writestr(path, _bytes_of(entry.content))
    return GeneratedFile(content=buffer.getvalue(), filename=filename, content_type='application/zip')
