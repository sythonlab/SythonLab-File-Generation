"""JSON Lines files: one JSON document per line."""
import json
from typing import Any, Dict, Iterable, List, Optional

from .blocks import Blank, Data, Heading, Lines, Table
from .files import GeneratedFile
from .json_format import _default, _value


def _records(block: Any) -> List[Any]:
    """The lines a block stands for: the items of a list or the rows of a table, one line each; the rest, one line."""
    if isinstance(block, Data):
        value = block.value
        return list(value) if isinstance(value, (list, tuple, set, frozenset)) else [value]
    if isinstance(block, (Lines, Table)):
        return list(_value(block))
    return [_value(block)]


def write(blocks: Iterable[Any], title: Optional[str], filename: str, options: Dict[str, Any]) -> GeneratedFile:
    """
    The writer of the 'jsonl' format. Every record is one line: the items of a `Data` list, the rows of a `Table`, the
    lines of a `Lines`; a `KeyValues`, a `Text` or a `Data` that is not a list is one line. Several blocks are written
    one after the other. `Heading` and `Blank` are left out. Options: `ensure_ascii` (False), `sort_keys` (False),
    `trailing_newline` (True; the usual end of a JSON Lines file) and `default` (a function that converts what JSON
    cannot write; it raises TypeError for what it does not know). A record is always written on a single line.
    """
    ensure_ascii = options.pop('ensure_ascii', False)
    sort_keys = options.pop('sort_keys', False)
    trailing_newline = options.pop('trailing_newline', True)
    default = options.pop('default', None)
    if options:
        raise TypeError(f"Unknown options for a JSON Lines file: {', '.join(sorted(options))}")

    convert = _default(default)
    lines = [json.dumps(record, ensure_ascii=ensure_ascii, sort_keys=sort_keys, default=convert, allow_nan=False,
                        separators=(',', ':'))
             for block in blocks if not isinstance(block, (Heading, Blank)) for record in _records(block)]
    text = '\n'.join(lines)
    if trailing_newline and lines:
        text += '\n'
    return GeneratedFile(content=text.encode('utf-8'), filename=filename, content_type='application/x-ndjson',
                         encoding='utf-8')
