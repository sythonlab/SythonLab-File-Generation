"""Excel files (.xlsx): sheets made of tables, titles and `Name: value` pairs, with the look of a report."""
import datetime
import re
from pathlib import Path
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .blocks import Blank, Heading, KeyValues, Lines, Note, PageBreak, Sheet, Table, Text, Total
from .data import Cell, Formula, Image, Link, columns_of, pairs_of, value_of
from .files import GeneratedFile
from .formats import FileFormat
from .generator import FileGenerator

CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
_MAX_TEXT = 32767          # the most characters a cell can hold
_FORBIDDEN_SHEET_CHARS = re.compile(r'[\[\]:*?/\\]')
_DEFAULTS = {
    'sheet_name': None, 'author': None, 'header_color': '#B4C7DC', 'title_color': '#729FCF', 'header_font_color': '#000000',
    'title_font_color': '#000000', 'total_color': '#E2E8F0', 'border': True,
    'date_format': 'dd-mm-yyyy', 'datetime_format': 'dd-mm-yyyy hh:mm AM/PM', 'freeze_header': False,
    'autofilter': False, 'max_width': 60, 'margin': 2, 'constant_memory': False,
}


def _text(value: Any) -> str:
    return str(value)[:_MAX_TEXT]


def _sheet_name(name: Any, used: List[str]) -> str:
    """A name Excel accepts (31 characters, none of []:*?/\\ and not repeated)."""
    base = _FORBIDDEN_SHEET_CHARS.sub(' ', str(name)).strip().strip("'") or 'Sheet'
    candidate, number = base[:31], 1
    while candidate.lower() in (item.lower() for item in used):
        number += 1
        suffix = f' ({number})'
        candidate = base[:31 - len(suffix)] + suffix
    used.append(candidate)
    return candidate


class _Writer:
    """Writes the blocks into the sheets of a workbook, one after the other."""

    def __init__(self, workbook, options: Dict[str, Any]):
        self.workbook = workbook
        self.options = options
        self.formats: Dict[Tuple, Any] = {}
        self.sheet_names: List[str] = []
        self.worksheet = None
        self.row = 0
        self.widths: Dict[int, float] = {}
        self.first_table_done = False
        self.columns: list = []
        self.covered: set = set()
        self.fixed_widths: Dict[int, float] = {}

    def format(self, **properties):
        key = tuple(sorted(properties.items()))
        if key not in self.formats:
            if self.options['border']:
                properties = {'border': 1, **properties}
            if properties.get('border') == 0:
                properties = {key: value for key, value in properties.items() if key != 'border'}
            self.formats[key] = self.workbook.add_format({'valign': 'vcenter', **properties})
        return self.formats[key]

    def start_sheet(self, name: Any):
        self.finish_sheet()
        self.worksheet = self.workbook.add_worksheet(_sheet_name(name, self.sheet_names))
        self.row = 0
        self.widths = {}
        self.first_table_done = False
        self.columns = []
        self.covered = set()
        self.fixed_widths = {}

    def finish_sheet(self):
        if self.worksheet is None:
            return
        for index, longest in self.widths.items():
            width = min(longest + self.options['margin'], self.options['max_width'])
            if index not in self.fixed_widths:
                self.worksheet.set_column(index, index, max(width, 4))
        for index, width in self.fixed_widths.items():
            self.worksheet.set_column(index, index, width)

    def grow(self, index: int, text: str, columns: int = 1):
        if columns > 1:
            return
        longest = max((len(line) for line in text.splitlines()), default=0)
        self.widths[index] = max(self.widths.get(index, 0), longest)

    def write_cell(self, column: int, value: Any, *, align: str = 'left', number_format: Optional[str] = None,
                   bold: bool = False, bg_color: Optional[str] = None, font_color: Optional[str] = None,
                   wrap: bool = False):
        span, look = (1, 1), {}
        if isinstance(value, Cell):
            span = (value.rows, value.columns)
            number_format = value.number_format or number_format
            if value.highlight:
                bold, bg_color = True, self.options['total_color']
            font_color = value.font_color or font_color
            bg_color = value.bg_color or bg_color
            bold = bold if value.bold is None else value.bold
            align = value.align or align
            wrap = wrap or value.wrap
            if value.font_size:
                look['font_size'] = value.font_size
            if value.border is not None:
                look['border'] = int(value.border)
            if value.height:
                self.worksheet.set_row(self.row, value.height)
            value = value.value
        if (self.row, column) in self.covered:
            if value is not None and value != '':
                raise ValueError(f'{value!r} is under a Cell that spans over it: give None there')
            return
        properties: Dict[str, Any] = {'align': align, **look}
        if bold:
            properties['bold'] = True
        if bg_color:
            properties['bg_color'] = bg_color
        if font_color:
            properties['font_color'] = font_color
        if wrap:
            properties['text_wrap'] = True
        sheet, row = self.worksheet, self.row
        merged = span != (1, 1)
        if merged:
            self.merge(column, span, self.format(**properties))
        if isinstance(value, Image):
            if not merged:
                sheet.write_blank(row, column, None, self.format(**properties))
            sheet.insert_image(row, column, str(value.path), {
                'x_scale': value.x_scale, 'y_scale': value.y_scale,
                'x_offset': value.x_offset, 'y_offset': value.y_offset})
        elif isinstance(value, Formula):
            if number_format:
                properties['num_format'] = number_format
            sheet.write_formula(row, column, value.text, self.format(**properties))
        elif isinstance(value, Link):
            properties.update(font_color='#0563C1', underline=1)
            sheet.write_url(row, column, value.url, self.format(**properties), _text(value))
            self.grow(column, _text(value), span[1])
        elif value is None or value == '':
            if not merged:
                sheet.write_blank(row, column, None, self.format(**properties))
        elif isinstance(value, bool):
            sheet.write_boolean(row, column, value, self.format(**properties))
        elif isinstance(value, (int, float, Decimal)) and value == value and value not in (float('inf'), float('-inf')):
            if number_format:
                properties['num_format'] = number_format
            sheet.write_number(row, column, float(value), self.format(**properties))
            self.grow(column, f'{value:,.2f}' if number_format and '.' in number_format else str(value), span[1])
        elif isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
            default = self.options['datetime_format'] if isinstance(value, datetime.datetime) else \
                self.options['date_format'] if isinstance(value, datetime.date) else 'hh:mm AM/PM'
            properties['num_format'] = number_format or default
            sheet.write_datetime(row, column, value, self.format(**properties))
            self.grow(column, properties['num_format'], span[1])
        else:
            text = _text(value)
            if '\n' in text:
                properties['text_wrap'] = True
            sheet.write_string(row, column, text, self.format(**properties))
            self.grow(column, text, span[1])

    def merge(self, column: int, span: Tuple[int, int], cell_format: Any):
        """Joins the cells from the current one; its value is written afterwards in the first one."""
        if self.options['constant_memory']:
            raise ValueError('A Cell cannot span several cells with constant_memory')
        rows, columns = span
        self.worksheet.merge_range(self.row, column, self.row + rows - 1, column + columns - 1, '', cell_format)
        self.covered.update((self.row + row, column + index) for row in range(rows) for index in range(columns)
                            if row or index)

    def table(self, block: Table):
        columns = self.columns = columns_of(block.columns)
        self.fixed_widths.update(
            {index: column.width for index, column in enumerate(columns) if column.width is not None})
        if block.header:
            self.table_header(columns)
        header_row = self.row - 1
        for row in block.rows:
            for index, column in enumerate(columns):
                value = value_of(row, column.key)
                if column.format is not None:
                    value = column.format(value)
                self.write_cell(index, value, align=column.align, number_format=column.number_format)
            self.row += 1
        if block.header and not self.first_table_done:
            if self.options['freeze_header']:
                self.worksheet.freeze_panes(header_row + 1, 0)
            if self.options['autofilter']:
                self.worksheet.autofilter(header_row, 0, max(self.row - 1, header_row), len(columns) - 1)
        self.first_table_done = True

    def table_header(self, columns: list):
        """The titles of the columns, under those of their groups."""
        style = {'align': 'center', 'bold': True, 'bg_color': self.options['header_color'],
                 'font_color': self.options['header_font_color']}
        paths = [column.groups for column in columns]
        first_row, depth = self.row, max(len(path) for path in paths) + 1
        if depth > 1 and self.options['constant_memory']:
            raise ValueError('Grouped columns cannot be written with constant_memory')
        for level in range(depth):
            self.row, index = first_row + level, 0
            while index < len(columns):
                path, end = paths[index], index
                if level < len(path):
                    while end + 1 < len(columns) and paths[end + 1][:level + 1] == path[:level + 1]:
                        end += 1
                    if end > index:
                        self.worksheet.merge_range(self.row, index, self.row, end, _text(path[level]),
                                                   self.format(**style))
                    else:
                        self.write_cell(index, path[level], **style)
                elif level == len(path):
                    if level < depth - 1:
                        self.worksheet.merge_range(self.row, index, first_row + depth - 1, index,
                                                   columns[index].heading, self.format(**style))
                        self.grow(index, columns[index].heading)
                    else:
                        title = columns[index].title
                        self.write_cell(index, title if isinstance(title, Cell) else columns[index].heading, **style)
                index = end + 1
        self.row = first_row + depth

    def total(self, block: Total):
        if not self.columns:
            raise ValueError('A Total block goes under a Table')
        for index, value in enumerate(block.values):
            column = self.columns[index] if index < len(self.columns) else None
            self.write_cell(index, value, align=column.align if column else 'left', bold=True,
                            bg_color=self.options['total_color'], number_format=column.number_format if column else None)
        self.row += 1

    def note(self, block: Note):
        width = max(len(self.columns), 2)
        text = _text(block.text)
        room = sum(min(self.widths.get(index, 0) + self.options['margin'], self.options['max_width'])
                   for index in range(width))
        lines = sum(len(line) // max(int(room), 1) + 1 for line in text.splitlines() or [''])
        cell_format = self.workbook.add_format({'italic': True, 'text_wrap': True, 'valign': 'top'})
        self.worksheet.merge_range(self.row, 0, self.row, width - 1, text, cell_format)
        self.worksheet.set_row(self.row, 15 * lines)
        self.row += 1

    def heading(self, block: Heading, width: int):
        main = block.level == 1
        properties = {'bold': True, 'align': 'center' if main else 'left',
                      'bg_color': self.options['title_color'] if main else None,
                      'font_color': self.options['title_font_color'] if main else None}
        text = _text(block.text)
        if width > 1:
            self.worksheet.merge_range(self.row, 0, self.row, width - 1, text,
                                       self.format(**{k: v for k, v in properties.items() if v}))
        else:
            self.write_cell(0, text, **properties)
        self.row += 1

    def blocks(self, blocks: List[Any]):
        for position, block in enumerate(blocks):
            if isinstance(block, Sheet):
                self.sheet(block)
                continue
            if self.worksheet is None:
                self.start_sheet(self.options['sheet_name'] or 'Sheet1')
            if isinstance(block, Heading):
                following = blocks[position + 1] if position + 1 < len(blocks) else None
                self.heading(block, len(columns_of(following.columns)) if isinstance(following, Table) else 1)
            elif isinstance(block, Table):
                self.table(block)
            elif isinstance(block, Note):
                self.note(block)
            elif isinstance(block, Total):
                self.total(block)
            elif isinstance(block, KeyValues):
                for name, value in pairs_of(block.data):
                    if block.skip_empty and (value is None or value == ''):
                        continue
                    self.write_cell(0, name, bold=True)
                    self.write_cell(1, value)
                    self.row += 1
            elif isinstance(block, Lines):
                for line in block.lines:
                    text = _text(line)
                    self.write_cell(0, re.sub(r'\s+', ' ', text).strip() if block.single_line else text)
                    self.row += 1
            elif isinstance(block, Text):
                for line in _text(block.text).splitlines():
                    self.write_cell(0, line)
                    self.row += 1
            elif isinstance(block, Blank):
                self.row += max(block.count, 0)
            elif isinstance(block, PageBreak):
                continue
            else:
                raise ValueError(f'A {type(block).__name__} block cannot be written in an Excel file')

    def sheet(self, block: Sheet):
        self.start_sheet(block.name)
        self.blocks(FileGenerator(FileFormat.EXCEL, block.content).blocks)


def write(blocks: Iterable[Any], title: Optional[str], filename: str, options: Dict[str, Any]) -> GeneratedFile:
    """
    The writer of the 'xlsx' format. A `Table` is a header row (bold, shaded and centered) and a row for each item; its
    columns can set their `number_format`; every column is as wide as its content unless its `Column` gives a `width` (see `max_width` and `margin`). A `Heading` is a row
    with the text (level 1: bold and shaded, spanning the columns of the table that follows it). A `KeyValues` is the
    name and the value in two columns, `Lines` and `Text` a cell for each line, `Blank` empty rows, `Total` a row of totals under the columns of the table before it, `Note` a wrapped remark across them. A `Sheet` starts a
    sheet with its name; what comes before the first one goes in a sheet named `sheet_name` (the title, or the name of the file, by default).
    Numbers are written as numbers, dates as dates and the rest as texts (never as formulas; one with line breaks wraps
    in its cell), `None` and an empty text as an empty cell, a `Link` as a link, a `Cell` with its span and look. Columns with a `group` have its titles
    above their heading.

    Options: `sheet_name`, `author` (of the properties of the file), `header_color` and `title_color` ('#B4C7DC' and
    '#729FCF'), `total_color` ('#E2E8F0'; the shading of a `Total` row), `header_font_color` and `title_font_color` ('#000000'), `border` (True), `date_format` ('dd-mm-yyyy'), `datetime_format` ('dd-mm-yyyy hh:mm AM/PM'),
    `freeze_header` (False; keeps the header of the first table in view), `autofilter` (False; filters on that header)
    `max_width` (60; the widest a fitted column gets) and `margin` (2; the characters a fitted column has
    besides its widest content), `constant_memory` (False; keeps only the row being written in memory, for very large
    files: give a `Table` a generator of rows. Columns with a `group` cannot be used with it).
    """
    import io

    import xlsxwriter

    unknown = set(options) - set(_DEFAULTS)
    if unknown:
        raise TypeError(f"Unknown options for an Excel file: {', '.join(sorted(unknown))}")
    settings = {**_DEFAULTS, **options}
    settings['sheet_name'] = settings['sheet_name'] or title or Path(filename).stem

    output = io.BytesIO()
    memory = 'constant_memory' if settings['constant_memory'] else 'in_memory'
    workbook = xlsxwriter.Workbook(output, {memory: True, 'remove_timezone': True})
    properties = {key: value for key, value in (('title', title), ('author', settings['author'])) if value}
    if properties:
        workbook.set_properties(properties)
    writer = _Writer(workbook, settings)
    writer.blocks(list(blocks))
    if writer.worksheet is None:
        writer.start_sheet(settings['sheet_name'] or 'Sheet1')
    writer.finish_sheet()
    workbook.close()
    return GeneratedFile(content=output.getvalue(), filename=filename, content_type=CONTENT_TYPE)
