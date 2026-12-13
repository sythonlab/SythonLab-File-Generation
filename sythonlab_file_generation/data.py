"""How the generators read the data they are given: mappings, dataclasses, objects and sequences, in the same way."""
import dataclasses
from dataclasses import dataclass
from typing import Any, Callable, Iterable, List, Mapping, Optional, Tuple, Union

Key = Union[str, int, Callable[[Any], Any]]


@dataclass(frozen=True)
class Link:
    """
    A value that opens an address when clicked (in a spreadsheet; the other formats show its text).

        Link('https://example.com/orders/7', 'Order 7')
    """
    url: str
    text: Any = None

    def __str__(self) -> str:
        return str(self.url if self.text is None else self.text)


@dataclass(frozen=True)
class Image:
    """A picture over a cell of a spreadsheet, from its path: `Cell(Image('logo.png', x_scale=0.5), columns=2)`."""
    path: Any
    x_scale: float = 1
    y_scale: float = 1
    x_offset: int = 0
    y_offset: int = 0

    def __str__(self) -> str:
        return ''


@dataclass(frozen=True)
class Formula:
    """
    A formula of a spreadsheet (`Formula('=SUM(A1:A9)')`). A text is never one: only this is calculated, so give it
    nothing that comes from a user.
    """
    text: str

    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True)
class Cell:
    """
    A value of a table with its own look in a spreadsheet; the other formats show its value.

        Cell('Ana Pérez', rows=2)                # shares its cell with the row below, which gives None there
        Cell(12, number_format='0')             # not the number format of its column
        Cell(980, highlight=True)               # bold and shaded like a total

    Args:
        value: what it shows, a `Link`, `Image` or `Formula` included
        rows, columns: how many cells it takes, down and to the right; the covered ones are given as None
        number_format: instead of the one of its column
        highlight: bold, with the shading of a `Total`
        font_color, bg_color: of its text and its background ('#C00000')
        bold, border: instead of those of the file (False leaves a blank cell as if nothing was written)
        align: 'left', 'right' or 'center', instead of that of its column
        font_size, wrap: of its text
        height: of its row

    As the title of a `Column` with `columns`, a heading spans the ones after it (give them '' as title).
    """
    value: Any = None
    rows: int = 1
    columns: int = 1
    number_format: Optional[str] = None
    highlight: bool = False
    font_color: Optional[str] = None
    bg_color: Optional[str] = None
    bold: Optional[bool] = None
    border: Optional[bool] = None
    align: Optional[str] = None
    font_size: Optional[float] = None
    wrap: bool = False
    height: Optional[float] = None

    def __post_init__(self):
        if self.rows < 1 or self.columns < 1:
            raise ValueError('A Cell takes at least one row and one column')
        if self.align not in (None, 'left', 'right', 'center'):
            raise ValueError(f"align must be 'left', 'right' or 'center', not {self.align!r}")

    def __str__(self) -> str:
        return '' if self.value is None else str(self.value)


@dataclass(frozen=True)
class Column:
    """
    A column of a table: where its value comes from and how it is shown. The formats that have columns (text, and
    the ones that will come) all read this same description.

        Column('name', 'Passenger')                         # the value of row['name'] / row.name
        Column('amount', 'Total', align='right')
        Column(lambda row: row.first + ' ' + row.last, 'Full name')
        Column('born', 'Born', format=lambda value: f'{value:%d-%b-%Y}')

    Args:
        key: the name of the key or attribute, the position in a tuple or list, or a function of the row
        title: the heading, `key` when it is a name and none is given
        align: 'left' (default), 'right' or 'center'
        format: a function of the value that returns what to show, instead of the default text of the value
        number_format: how a spreadsheet shows the number or date of the column ('$#,##0.00', 'dd-mm-yyyy'); the
            file decides when it is not given
        group: the titles that go above the heading (a text, or several from the top down) in a spreadsheet; the
            consecutive columns with the same one share its cell, and a heading with none takes the whole height

            Column('a', 'Total', group=('Routes', 'SCU-HAV'))
        width: of the column in a spreadsheet, instead of fitting its content
    """
    key: Key
    title: Optional[str] = None
    align: str = 'left'
    format: Optional[Callable[[Any], Any]] = None
    number_format: Optional[str] = None
    group: Any = ()
    width: Optional[float] = None

    def __post_init__(self):
        if self.group in (None, ''):
            object.__setattr__(self, 'group', ())
        if self.align not in ('left', 'right', 'center'):
            raise ValueError(f"align must be 'left', 'right' or 'center', not {self.align!r}")

    @property
    def groups(self) -> Tuple[str, ...]:
        titles = self.group if isinstance(self.group, (tuple, list)) else (self.group,)
        return tuple(str(title) for title in titles)

    @property
    def heading(self) -> str:
        if self.title is not None:
            return str(self.title)
        return str(self.key) if isinstance(self.key, (str, int)) else ''


def columns_of(columns: Iterable[Union[str, Column]]) -> List[Column]:
    """The columns given as `Column` or as plain names, all as `Column`."""
    result = [column if isinstance(column, Column) else Column(column) for column in columns]
    if not result:
        raise ValueError('At least one column is needed')
    return result


def value_of(row: Any, key: Key) -> Any:
    """The value of `key` in a row: a function of it, a key of a mapping, a position of a tuple or an attribute."""
    if callable(key):
        return key(row)
    if isinstance(row, Mapping):
        return row.get(key)
    if isinstance(key, int) and isinstance(row, (tuple, list)):
        return row[key] if -len(row) <= key < len(row) else None
    return getattr(row, str(key), None)


def pairs_of(data: Any) -> List[Tuple[str, Any]]:
    """
    The (name, value) pairs of a mapping, a dataclass instance or a sequence of pairs. A dataclass field is shown with
    its `metadata={'title': '...'}` when it has one, and left out with `metadata={'hidden': True}`.
    """
    if dataclasses.is_dataclass(data) and not isinstance(data, type):
        return [(str(field.metadata.get('title', field.name)), getattr(data, field.name))
                for field in dataclasses.fields(data) if not field.metadata.get('hidden')]
    if isinstance(data, Mapping):
        return [(str(name), value) for name, value in data.items()]
    return [(str(name), value) for name, value in data]
