"""JSON files: a data structure, or the content blocks as data."""
import dataclasses
import datetime
import enum
import json
import uuid
from decimal import Decimal
from pathlib import PurePath
from typing import Any, Callable, Dict, Iterable, Optional

from .blocks import Blank, Data, Heading, KeyValues, Lines, Table, Text
from .data import columns_of, pairs_of, value_of
from .files import GeneratedFile


def _builtin(value: Any) -> Any:
    """What `json` cannot write by itself: dataclasses, decimals, dates, enums, ids, paths and sets."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {field.name: getattr(value, field.name) for field in dataclasses.fields(value)
                if not field.metadata.get('hidden')}
    if isinstance(value, Decimal):
        return str(value)  # as text, so no digit is lost
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, (uuid.UUID, PurePath)):
        return str(value)
    if isinstance(value, (set, frozenset)):
        try:
            return sorted(value)
        except TypeError:
            return list(value)
    raise TypeError(f'{type(value).__name__} is not JSON serializable; give a `default` option that converts it')


def _default(extra: Optional[Callable[[Any], Any]]) -> Callable[[Any], Any]:
    """The converter of `json.dumps`: the `default` option first, then the built-in ones."""
    def default(value: Any) -> Any:
        if extra is not None:
            try:
                return extra(value)
            except TypeError:
                pass
        return _builtin(value)
    return default


def _value(block: Any) -> Any:
    """The data a block stands for."""
    if isinstance(block, Data):
        return block.value
    if isinstance(block, KeyValues):
        return {name: value for name, value in pairs_of(block.data)
                if not (block.skip_empty and (value is None or value == ''))}
    if isinstance(block, Table):
        columns = columns_of(block.columns)
        names = [column.key if isinstance(column.key, str) else column.heading or str(index)
                 for index, column in enumerate(columns)]
        return [{name: value_of(row, column.key) for name, column in zip(names, columns)} for row in block.rows]
    if isinstance(block, Lines):
        return list(block.lines)
    if isinstance(block, Text):
        return str(block.text)
    raise TypeError(f'A JSON file cannot show {block!r}')


def write(blocks: Iterable[Any], title: Optional[str], filename: str, options: Dict[str, Any]) -> GeneratedFile:
    """
    The writer of the 'json' format. One block is the document; several are a list of them. `Heading` and `Blank` are
    left out, they are not data. Options: `indent` (2; None for a single line), `ensure_ascii` (False: accents and
    other characters are written as they are, in UTF-8), `sort_keys` (False), `trailing_newline` (True) and `default`
    (a function that converts what JSON cannot write; it raises TypeError for what it does not know).
    """
    indent = options.pop('indent', 2)
    ensure_ascii = options.pop('ensure_ascii', False)
    sort_keys = options.pop('sort_keys', False)
    trailing_newline = options.pop('trailing_newline', True)
    default = options.pop('default', None)
    if options:
        raise TypeError(f"Unknown options for a JSON file: {', '.join(sorted(options))}")

    values = [_value(block) for block in blocks if not isinstance(block, (Heading, Blank))]
    if not values:
        raise ValueError('A JSON file needs content: a Data block (or a KeyValues, Table, Lines or Text)')
    text = json.dumps(values[0] if len(values) == 1 else values, indent=indent, ensure_ascii=ensure_ascii,
                      sort_keys=sort_keys, default=_default(default), allow_nan=False)
    if trailing_newline:
        text += '\n'
    return GeneratedFile(content=text.encode('utf-8'), filename=filename, content_type='application/json',
                         encoding='utf-8')
