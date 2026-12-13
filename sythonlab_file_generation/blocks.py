"""The content of a file, in pieces that do not depend on the format: each format knows how to write them."""
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence, Union

from .data import Column


@dataclass
class Heading:
    """A title. `level` 1 is the main one, 2 a section, 3 and more a minor one (each format decides how to show it)."""
    text: Any
    level: int = 1


@dataclass
class Text:
    """
    A text that is already made, written as it is (its line breaks are kept). A line break at its end is not
    doubled when the file ends with one, and an empty text writes nothing.
    """
    text: Any


@dataclass
class Lines:
    """One line for each item. `single_line` turns every run of spaces and line breaks of an item into one space."""
    lines: Iterable[Any]
    single_line: bool = False


@dataclass
class KeyValues:
    """
    A `Name: value` for each pair of a mapping, a dataclass instance (a field shows its `metadata={'title': ...}` and
    `metadata={'hidden': True}` leaves it out) or a sequence of (name, value) pairs.

    Args:
        separator: what goes between the name and the value
        align: starts all the values in the same column
        skip_empty: leaves out the pairs with no value (None or an empty text)
    """
    data: Any
    separator: str = ': '
    align: bool = False
    skip_empty: bool = False


@dataclass
class Table:
    """
    Rows under the titles of its columns. A row is a mapping, a dataclass instance or other object (its attributes) or
    a tuple or list (positions). `columns` are names or `Column`s.
    """
    rows: Iterable[Any]
    columns: Iterable[Union[str, Column]]
    header: bool = True


@dataclass
class Data:
    """
    A data structure (dict, list, dataclass, numbers, texts, dates...) written as it is, for the formats made of data
    (JSON). A text file cannot show it.
    """
    value: Any


@dataclass
class Html:
    """
    HTML that is already made, written as it is (a whole document, for a file of the HTML format). Anything with a
    `__str__` works, like the safe strings of a template engine.
    """
    markup: Any

    def render(self) -> str:
        """The HTML. A block of another source (a template) gives its own."""
        return str(self.markup)


@dataclass
class Contact:
    """
    A person or company for a contact card (vCard). Emails, phones and urls are texts, or `(value, type)` pairs where
    the type is a text like 'WORK' or a tuple of them (`('+1 555 0100', ('WORK', 'VOICE'))`).

        Contact('Ana Pérez', given='Ana', family='Pérez', emails=[('ana@example.com', 'WORK')],
                organization='Acme', photo=open('ana.jpg', 'rb').read())

    `name` is the name to show; `given` and `family` are the parts of it (taken from `name` when they are not given:
    the first word is the given name and the rest the family name). `photo` is the bytes of a JPEG, PNG or GIF.
    """
    name: str
    given: Optional[str] = None
    family: Optional[str] = None
    emails: Sequence[Any] = ()
    phones: Sequence[Any] = ()
    urls: Sequence[Any] = ()
    organization: Optional[str] = None
    job_title: Optional[str] = None
    note: Optional[str] = None
    photo: Optional[bytes] = None


@dataclass
class Entry:
    """
    A file inside an archive (ZIP). `content` is the bytes, a text, a `GeneratedFile`, a `FileGenerator` (it is built),
    a path on disk or an open file. `name` is where it goes in the archive, with `/` for folders
    (`'2026/report.txt'`); when it is not given the file brings its own (a generated file, a path or a named open
    file), and it is needed for bytes and texts.

        Entry(b'...', 'photos/ana.jpg')
        Entry(FileGenerator(FileFormat.JSON, Data(data), filename='data'))      # data.json
        Entry(Path('/srv/passports/ana.png'), 'passports/Ana.png')
    """
    content: Any
    name: Optional[str] = None


@dataclass
class Directory:
    """
    Every file of a folder on disk (and of the folders inside it, empty ones left out), for an archive. They keep their
    place under `name` ('' puts them at the top of the archive, the default).

        Directory(tmpdir)                    # tmpdir/a.pdf -> a.pdf
        Directory(tmpdir, 'itineraries')     # tmpdir/a.pdf -> itineraries/a.pdf
    """
    path: Any
    name: str = ''


@dataclass
class Pdf:
    """
    A PDF that already exists, to put in a PDF file as it is, between the pages made from the other blocks (a document
    to attach, a page to merge). `source` is the bytes, a path, a `GeneratedFile`, a `FileGenerator` (it is built) or
    an open file.

        Pdf('/srv/docs/passport.pdf')
        Pdf(pdf_bytes, pages='1-3,5')        # only those pages (counted from 1; '4-' is from 4 to the end)
        Pdf(pdf_bytes, rotate=90)            # turned clockwise (a multiple of 90)
    """
    source: Any
    pages: Optional[Union[str, Sequence[int]]] = None
    rotate: int = 0

    def __post_init__(self):
        if self.rotate % 90:
            raise ValueError('rotate must be a multiple of 90 degrees')


@dataclass
class Total:
    """
    A row of totals under the `Table` before it (Excel): its values go under the columns of the table, in order (`None`
    leaves a column empty), in bold and shaded, with the number format of each column.

        Total([None, None, sum(amounts), sum(fees)])
    """
    values: Sequence[Any]


@dataclass
class Note:
    """
    A remark about the table before it (Excel): a wrapped text across the columns of that table, which does not widen
    them.
    """
    text: Any


@dataclass
class Sheet:
    """
    A sheet of a workbook (Excel): its name and what goes in it. What is not inside a `Sheet` goes in the first one.

        Sheet('Passengers', [Heading('Passengers'), Table(rows, columns)])
    """
    name: str
    content: Any = ()


@dataclass
class PageBreak:
    """The text that follows starts on a new page (PDF)."""


@dataclass
class Blank:
    """Empty space: `count` lines."""
    count: int = 1


Block = Union[Heading, Text, Lines, KeyValues, Table, Data, Html, Contact, Entry, Directory, Pdf, Sheet, Total, Note,
              PageBreak, Blank]
BLOCK_TYPES = (Heading, Text, Lines, KeyValues, Table, Data, Html, Contact, Entry, Directory, Pdf, Sheet, Total, Note,
               PageBreak, Blank)
