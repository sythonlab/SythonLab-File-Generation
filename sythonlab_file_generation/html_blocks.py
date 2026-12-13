"""The content blocks as HTML, for the formats that are made from a page (PDF)."""
import html as html_lib
from typing import Any, Iterable, List, Optional

from .blocks import Blank, Data, Heading, Html, KeyValues, Lines, PageBreak, Table, Text
from .data import columns_of, pairs_of, value_of

BASE_CSS = """
body { margin: 0; font-family: Helvetica, Arial, sans-serif; font-size: 10pt; color: #1e293b; line-height: 1.4; }
h1, h2, h3, h4, h5, h6 { margin: 0 0 6pt; color: #0f172a; }
h1 { font-size: 18pt; } h2 { font-size: 14pt; } h3 { font-size: 12pt; }
p, .line { margin: 0 0 4pt; white-space: pre-wrap; }
table { border-collapse: collapse; width: 100%; margin: 0 0 8pt; }
th, td { border: 0.5pt solid #94a3b8; padding: 3pt 5pt; vertical-align: top; }
th { background: #e2e8f0; text-align: left; }
table.key-values td { border: none; padding: 1pt 8pt 1pt 0; }
table.key-values td:first-child { font-weight: bold; white-space: nowrap; width: 1%; }
"""


def _escape(value: Any) -> str:
    return html_lib.escape('' if value is None else str(value))


def _fragment(block: Any) -> str:
    if isinstance(block, Html):
        return block.render()
    if isinstance(block, Heading):
        level = min(max(int(block.level), 1), 6)
        return f'<h{level}>{_escape(block.text)}</h{level}>'
    if isinstance(block, Text):
        return f'<p>{_escape(block.text)}</p>'
    if isinstance(block, Lines):
        lines = (str(line).replace('\r\n', ' ').replace('\n', ' ') if block.single_line else str(line)
                 for line in block.lines)
        return ''.join(f'<div class="line">{_escape(line)}</div>' for line in lines)
    if isinstance(block, KeyValues):
        rows = [(name, value) for name, value in pairs_of(block.data)
                if not (block.skip_empty and (value is None or value == ''))]
        body = ''.join(f'<tr><td>{_escape(name)}</td><td>{_escape(value)}</td></tr>' for name, value in rows)
        return f'<table class="key-values">{body}</table>'
    if isinstance(block, Table):
        columns = columns_of(block.columns)
        head = ''
        if block.header:
            head = '<thead><tr>' + ''.join(
                f'<th style="text-align:{column.align}">{_escape(column.heading)}</th>' for column in columns
            ) + '</tr></thead>'
        rows = []
        for row in block.rows:
            cells = []
            for column in columns:
                value = value_of(row, column.key)
                text = column.format(value) if column.format else value
                cells.append(f'<td style="text-align:{column.align}">{_escape(text)}</td>')
            rows.append('<tr>' + ''.join(cells) + '</tr>')
        return f'<table>{head}<tbody>{"".join(rows)}</tbody></table>'
    if isinstance(block, Blank):
        return '<div style="height:%dem"></div>' % (block.count * 1)
    if isinstance(block, PageBreak):
        return '<div style="break-after: page"></div>'
    if isinstance(block, Data):
        raise TypeError('A PDF file cannot show a Data block: give it a Table, KeyValues, Lines or Text')
    raise TypeError(f'A PDF file cannot show {block!r}')


def is_document(markup: str) -> bool:
    """Whether the markup is a whole HTML document (and not a piece to put in one)."""
    start = markup.lstrip()[:200].lower()
    return start.startswith('<!doctype') or start.startswith('<html')


def page_of(blocks: Iterable[Any], title: Optional[str], show_title: bool) -> str:
    """The HTML of a group of blocks: a whole document written as one block is used as it is."""
    blocks = list(blocks)
    if len(blocks) == 1 and isinstance(blocks[0], Html):
        markup = blocks[0].render()
        if is_document(markup):
            return markup
    fragments: List[str] = []
    for block in blocks:
        fragment = _fragment(block)
        if isinstance(block, Html) and is_document(fragment):
            raise ValueError('A whole HTML document has to be the only block of its pages: give the others as pieces')
        fragments.append(fragment)
    heading = f'<h1>{_escape(title)}</h1>' if show_title and title else ''
    return ('<!DOCTYPE html><html><head><meta charset="utf-8">'
            f'<title>{_escape(title)}</title><style>{BASE_CSS}</style></head>'
            f'<body>{heading}{"".join(fragments)}</body></html>')
