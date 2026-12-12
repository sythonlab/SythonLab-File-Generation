"""Plain text files: lines, `Name: value` blocks and aligned tables, built from the data as it is."""
import datetime
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Union

from .blocks import Blank, Heading, KeyValues, Lines, Table, Text
from .data import Column, columns_of, pairs_of, value_of
from .files import GeneratedFile


def _width(text: str) -> int:
    """The columns a text takes on a monospaced display: wide characters (CJK, emoji) take two, accents none."""
    return sum(0 if unicodedata.combining(char) else 2 if unicodedata.east_asian_width(char) in 'WF' else 1
               for char in text)


def _pad(text: str, width: int, align: str = 'left') -> str:
    space = max(width - _width(text), 0)
    if align == 'right':
        return ' ' * space + text
    if align == 'center':
        return ' ' * (space // 2) + text + ' ' * (space - space // 2)
    return text + ' ' * space


def _one_line(text: str) -> str:
    """Any run of spaces and line breaks as a single space"""
    return ' '.join(text.split())


class TextDocument:
    """
    A text file that is built line by line and then generated. Every method returns the document, so they chain.

        document = (TextDocument('passenger.txt', empty='-')
                    .title('Passenger')
                    .key_values({'Name': 'Ana Pérez', 'Phone': None, 'Age': 31})
                    .blank()
                    .table(passengers, ['name', Column('total', 'Total', align='right')]))
        file = document.build()          # a GeneratedFile: .content, .filename, .content_type, .save(...)

    Args:
        filename: the name of the generated file
        encoding: how the text is written ('utf-8' by default)
        bom: writes the UTF-8 byte order mark (what some Windows programs need to read the accents); only for 'utf-8'
        newline: the line break of the file: '\\n' (default), '\\r\\n' for Windows or '\\r'. Line breaks inside what
            is added are converted to it
        trailing_newline: ends the file with a line break (default), as the text files of the Unix tools
        empty: what to show for a missing value (None) in `key_values` and `table`
        date_format: how a date is shown in `key_values` and `table` ('%Y-%m-%d' by default)
        datetime_format: how a date and time is shown ('%Y-%m-%d %H:%M' by default)
    """
    content_type = 'text/plain'

    def __init__(self, filename: str = 'file.txt', *, encoding: str = 'utf-8', bom: bool = False,
                 newline: str = '\n', trailing_newline: bool = True, empty: str = '',
                 date_format: str = '%Y-%m-%d', datetime_format: str = '%Y-%m-%d %H:%M'):
        if newline not in ('\n', '\r\n', '\r'):
            raise ValueError(r"newline must be '\n', '\r\n' or '\r'")
        if bom and encoding.lower().replace('_', '-') not in ('utf-8', 'utf8'):
            raise ValueError("bom is only for the 'utf-8' encoding")
        self.filename = filename
        self.encoding = 'utf-8-sig' if bom else encoding
        self.newline = newline
        self.trailing_newline = trailing_newline
        self.empty = empty
        self.date_format = date_format
        self.datetime_format = datetime_format
        self._lines: List[str] = []

    # What goes in

    def line(self, text: Any = '', *, single_line: bool = False) -> 'TextDocument':
        """
        Adds a line. A text with line breaks adds all of them as they are, unless `single_line` turns every run of
        spaces and line breaks into one space (for a value that has to stay in its line).
        """
        text = str(text).replace('\r\n', '\n').replace('\r', '\n')
        self._lines.append(_one_line(text) if single_line else text)
        return self

    def text(self, text: Any) -> 'TextDocument':
        """Adds a text that is already made, as it is: its line breaks are kept and the one at its end is not doubled."""
        text = str(text).replace('\r\n', '\n').replace('\r', '\n')
        if text.endswith('\n'):
            text = text[:-1]
        elif text == '':
            return self
        self._lines.append(text)
        return self

    def lines(self, lines: Iterable[Any], *, single_line: bool = False) -> 'TextDocument':
        """Adds each of the lines; see `line()`."""
        for text in lines:
            self.line(text, single_line=single_line)
        return self

    def blank(self, count: int = 1) -> 'TextDocument':
        """Adds empty lines."""
        self._lines.extend([''] * count)
        return self

    def title(self, text: Any, *, underline: Optional[str] = '=') -> 'TextDocument':
        """Adds a line with the text and, below it, a line of `underline` as long as it (None for no line)."""
        text = _one_line(str(text))
        self._lines.append(text)
        if underline:
            self._lines.append((underline * _width(text))[:_width(text)])
        return self

    def key_values(self, data: Any, *, separator: str = ': ', align: bool = False,
                   skip_empty: bool = False) -> 'TextDocument':
        """
        Adds a `Name: value` line for each pair of a mapping, a dataclass instance (its fields; a field shows its
        `metadata={'title': ...}` and `metadata={'hidden': True}` leaves it out) or a sequence of (name, value).

        Args:
            separator: what goes between the name and the value
            align: starts all the values in the same column
            skip_empty: leaves out the pairs with no value (None or an empty text)
        """
        pairs = [(_one_line(name), value) for name, value in pairs_of(data)
                 if not (skip_empty and (value is None or value == ''))]
        width = max((_width(name + separator) for name, _value in pairs), default=0) if align else 0
        for name, value in pairs:
            self._lines.append((_pad(name + separator, width) + self._show(value)).rstrip())
        return self

    def table(self, rows: Iterable[Any], columns: Iterable[Union[str, Column]], *, header: bool = True,
              separator: str = '  ', rule: Optional[str] = '-') -> 'TextDocument':
        """
        Adds the rows as aligned columns. A row is a mapping, a dataclass instance or other object (its attributes)
        or a tuple or list (positions).

        Args:
            columns: the names of the keys or attributes, or `Column`s for the title, alignment and format
            header: starts with the titles of the columns
            separator: what goes between two columns
            rule: the character of a line under the titles (None for no line)
        """
        columns = columns_of(columns)
        body = [[self._show(column.format(value_of(row, column.key)) if column.format
                            else value_of(row, column.key)) for column in columns] for row in rows]
        titles = [column.heading for column in columns]
        widths = [max([_width(titles[index]) if header else 0] + [_width(cells[index]) for cells in body])
                  for index in range(len(columns))]

        def render(cells: List[str]) -> str:
            return separator.join(_pad(cell, widths[index], columns[index].align)
                                  for index, cell in enumerate(cells)).rstrip()

        if header:
            self._lines.append(render(titles))
            if rule:
                self._lines.append(render([(rule * width)[:width] for width in widths]))
        self._lines.extend(render(cells) for cells in body)
        return self

    # What comes out

    def build(self) -> GeneratedFile:
        """The generated file."""
        text = '\n'.join(self._lines)
        if self._lines and self.trailing_newline:
            text += '\n'
        if self.newline != '\n':
            text = text.replace('\n', self.newline)
        charset = 'utf-8' if self.encoding == 'utf-8-sig' else self.encoding
        return GeneratedFile(content=text.encode(self.encoding), filename=self.filename,
                             content_type=f'{self.content_type}; charset={charset}', encoding=self.encoding)

    def __str__(self) -> str:
        return self.build().text

    # How a value is shown

    def _show(self, value: Any) -> str:
        if value is None:
            return self.empty
        if isinstance(value, datetime.datetime):
            text = value.strftime(self.datetime_format)
        elif isinstance(value, datetime.date):
            text = value.strftime(self.date_format)
        else:
            text = str(value)
        return _one_line(text)


def write(blocks: Iterable[Any], title: Optional[str], filename: str, options: Dict[str, Any]) -> GeneratedFile:
    """
    The writer of the 'txt' format: the blocks of a FileGenerator as a text file. `options` are those of
    `TextDocument`, and `show_title` (default False) writes the title of the document on top.
    """
    show_title = options.pop('show_title', False)
    document = TextDocument(filename, **options)
    if show_title and title:
        document.title(title).blank()
    for block in blocks:
        if isinstance(block, Heading):
            document.title(block.text, underline={1: '=', 2: '-'}.get(block.level))
        elif isinstance(block, Text):
            document.text(block.text)
        elif isinstance(block, Lines):
            document.lines(block.lines, single_line=block.single_line)
        elif isinstance(block, KeyValues):
            document.key_values(block.data, separator=block.separator, align=block.align,
                                skip_empty=block.skip_empty)
        elif isinstance(block, Table):
            document.table(block.rows, block.columns, header=block.header)
        elif isinstance(block, Blank):
            document.blank(block.count)
        else:
            raise TypeError(f'A text file cannot show {block!r}')
    return document.build()
