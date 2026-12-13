# Sython Lab File Generation

Files built from the data you already have. You tell a `FileGenerator` the **format**, the **title** and the
**content**; it writes the file. Your code decides *what* goes in the file, the library decides *how* it is written.

- **Text** (`.txt`): lines, `Name: value` blocks and aligned tables, with the encoding, BOM and line breaks you need.
- **JSON Lines** (`.jsonl`): one JSON document per line, for records that are read or sent one by one.
- **JSON** (`.json`): a data structure (dicts, lists, dataclasses, decimals, dates...) or the content blocks as data.
- **HTML** (`.html`): the markup you already have (a whole document), or a Django template rendered in the language you say.
- **PDF** (`.pdf`): pages from HTML with a header, footer, page numbers and watermark on every page, merging of PDFs.
- **Excel** (`.xlsx`): sheets made of titles, tables and `Name: value` pairs, with typed cells (numbers, dates), formats and columns that fit their content.
- **ZIP** (`.zip`): files of any other format, or yours, in folders, built in memory.
- **vCard** (`.vcf`): contact cards from `Contact` blocks (name, emails, phones, organization, photo...).
- **Coming**: Word.

Each format that needs a package installs on its own, so a project that only writes text files does not carry the others.

```bash
pip install sythonlab-file-generation
```

Python 3.9+. The text format has no dependencies.

## FileGenerator

```python
from sythonlab_file_generation import FileFormat, FileGenerator, Heading, KeyValues, Table, Blank, Column

generator = FileGenerator(
    FileFormat.TXT,                                     # the format: a FileFormat (or its name, "txt")
    [                                                   # the content: a block, a text or a list of them
        Heading("Report"),
        KeyValues({"Vendor": "Ana", "Phone": None}, align=True),
        Blank(),
        Table(rows, ["name", Column("total", "Total", align="right")]),
    ],
    title="Report",                                     # the title of the document
    filename="report",                                  # the extension of the format is added if it is missing
    empty="-",                                          # the options of the format
)

generator.build()          # a GeneratedFile (below)
generator.to_bytes()       # the bytes
generator.to_buffer()      # a BytesIO at its start
generator.save("/tmp")     # writes /tmp/report.txt and returns its Path (or give the full path of the file)
```

```
Report
======
Vendor: Ana
Phone:  -

name        Total
---------  ------
Ana Pérez  1250.5
Luis            9
```

- `title`: the title of the document. A format that has one shows it (in a text file, with `show_title=True`), and it
  names the file when there is no `filename`.
- `filename`: the name; the extension of the format is added when it does not end with it. It is made safe (no folders
  or reserved characters).
- `extension`: another extension for the file (`extension=".edi"` for a text file with that name); the format and the
  content type do not change.
- `add(*blocks)` adds more content before generating; the same generator can be generated again.

### The content: blocks

The blocks do not depend on the format: the same content can be a text, an Excel sheet or a PDF.

| Block | |
|---|---|
| `Heading(text, level=1)` | a title; level 1 is the main one, 2 a section, 3 and more a minor one |
| `Text(text)` | a text that is already made, written as it is (its line breaks are kept; the one at its end is not doubled) |
| `Lines(lines, single_line=False)` | a line for each item; `single_line` turns every run of spaces and line breaks of an item into one space, for a value that has to stay in its line |
| `KeyValues(data, separator=": ", align=False, skip_empty=False)` | a `Name: value` for each pair of a mapping, a dataclass instance or a list of (name, value) |
| `Table(rows, columns, header=True)` | rows under the titles of the columns |
| `Html(markup)` | HTML that is already made, written as it is; the HTML format is made only of these |
| `Directory(path, name='')` | every file of a folder, for an archive (ZIP) |
| `Sheet(name, content)` | a sheet of a workbook (Excel) with its content |
| `Total(values)` | a row of totals under the columns of the table before it (Excel) |
| `Note(text)` | a wrapped remark across the columns of the table before it (Excel) |
| `Pdf(source, pages=None, rotate=0)` | a PDF that exists, merged where it is; `PageBreak()` starts a page |
| `Entry(content, name=None)` | a file of an archive; the ZIP format is made only of these |
| `Contact(name, ...)` | a contact card; the vCard format is made only of these |
| `Data(value)` | a data structure written as it is, for the formats made of data (JSON); a text file cannot show it |
| `Blank(count=1)` | empty lines |

A string given as content is a `Text`, alone or inside the list, so a text that is already made needs no block:

```python
FileGenerator("txt", report_text, filename="report").save("/tmp")
FileGenerator("txt", ["Header line", Table(rows, ["name"]), "Footer line"])
```

A dataclass works as the data of `KeyValues`; a field can have a title and be hidden:

```python
@dataclass
class Passenger:
    name: str
    passport: str = field(default="", metadata={"title": "Passport number"})
    secret: str = field(default="", metadata={"hidden": True})

FileGenerator("txt", KeyValues(Passenger("Ana", "A1")), filename="passenger").build().text
# name: Ana
# Passport number: A1
```

A row of a `Table` is a dict, a dataclass, any object (its attributes) or a tuple or list (positions). Columns are
names or `Column(key, title, align, format)` (in Excel, `group=` puts shared titles above the headings and a `Link(url,
text)` value opens an address); the key can also be a position or a function of the row:

```python
Column("born", "Born", format=lambda value: f"{value:%d-%b-%Y}")
Column(lambda row: f"{row.first} {row.last}", "Full name")
Column(2, "Total", align="right")        # the third item of a tuple
```

In Excel, a `Cell(value, rows=2)` joins the cells below or to the right (`columns=`; give `None` in the covered ones),
takes its own `number_format` and `font_color` and, with `highlight=True`, is shaded like a total. As the `title`
of a `Column`, `Cell('Details', columns=3)` heads the next two too (give them `''` as title).

For files with a fixed layout: `Column(width=)`; the `bg_color`, `bold`, `border`, `align`, `font_size`, `wrap` and row
`height` of a `Cell`; and `Image(path)` and `Formula('=SUM(A1:A9)')` as values. Use a `Table(..., header=False)` to
place every row yourself.

In Excel, `constant_memory=True` writes very large tables row by row (give the `Table` a generator of rows).

Columns of a text file are aligned by what is shown: wide characters take two places and accents none.

### Options of the text format

| Option | Default | |
|---|---|---|
| `encoding` | `"utf-8"` | any Python codec; a character it cannot hold raises instead of being lost |
| `bom` | `False` | writes the UTF-8 byte order mark, which some Windows programs need to read the accents |
| `newline` | `"\n"` | `"\r\n"` for Windows; line breaks inside the content are converted to it |
| `trailing_newline` | `True` | ends the file with a line break |
| `empty` | `""` | what to show for a missing value (None) |
| `date_format` | `"%Y-%m-%d"` | how a date is shown |
| `datetime_format` | `"%Y-%m-%d %H:%M"` | how a date and time is shown |
| `show_title` | `False` | writes the title of the document on top |

An unknown option is a `TypeError`, not silently ignored.

### JSON

```python
FileGenerator(FileFormat.JSON, Data({"name": "Ana", "total": Decimal("1250.50"), "day": date(2026, 12, 12)}),
              filename="passenger").build()
# {
#   "name": "Ana",
#   "total": "1250.50",
#   "day": "2026-12-12"
# }
```

One block is the whole document; several are a list of them. The other blocks are data too: `KeyValues` is an object,
`Table` a list of objects (each key is the name of its column, or its title when the key is a position or a function;
the values are the raw ones, `Column(format=...)` is for text) and `Lines` a list. `Heading` and `Blank` are not data and
are left out; a JSON file with no data at all is a `ValueError`.

What `json` cannot write by itself is converted: a dataclass to an object (a `metadata={'hidden': True}` field stays
out), a `Decimal` to a string (no digit is lost), dates and times to ISO 8601, an `Enum` to its value, `UUID` and paths to
a string and a set to a sorted list. Anything else is a `TypeError`, unless you give a `default` function that converts
it (and raises `TypeError` for what it does not know, so the built-in conversions still apply).

| Option | Default | |
|---|---|---|
| `indent` | `2` | `None` for a single line |
| `ensure_ascii` | `False` | accents and other characters are written as they are (the file is always UTF-8) |
| `sort_keys` | `False` | |
| `trailing_newline` | `True` | ends the file with a line break |
| `default` | `None` | converts what JSON cannot write; raise `TypeError` for what it does not know |

`NaN` and infinity are an error: they are not valid JSON.

### JSON Lines

```python
FileGenerator(FileFormat.JSONL, Data([{"a": 1}, {"b": Decimal("2.50")}]), filename="lines").build()
# {"a":1}
# {"b":"2.50"}
```

One JSON document per line (`.jsonl`, `application/x-ndjson`). The items of a `Data` list, the rows of a `Table` and the
lines of a `Lines` are one line each; a `KeyValues`, a `Text` or a `Data` that is not a list is one line. Several blocks
are written one after the other; `Heading` and `Blank` are left out. An empty list is an empty file. The values are
converted as in JSON, and a record is always written on a single line (compact separators).

| Option | Default | |
|---|---|---|
| `ensure_ascii` | `False` | |
| `sort_keys` | `False` | |
| `trailing_newline` | `True` | the usual end of a JSON Lines file |
| `default` | `None` | as in JSON |

### HTML

```python
FileGenerator(FileFormat.HTML, Html("<!DOCTYPE html><html>...</html>"), filename="report").build()
```

The `Html` blocks are written one after the other, as they are: the library does not wrap or change the markup (a whole
document is one block), and anything with a `__str__` works, like the safe strings of a template engine. Another kind
of block is a `TypeError`. The only option is `encoding` (`"utf-8"`); the document says its own charset, so it has to
match it. The content type is `text/html; charset=...`.

### vCard

```python
FileGenerator(FileFormat.VCARD, Contact("Ana Pérez", emails=[("ana@example.com", "WORK")],
                                        phones=[("+1 555 0100", ("WORK", "VOICE"))], organization="Acme",
                                        photo=photo_bytes), filename="ana").build()
```

A contact card (`.vcf`, vCard 3.0, `text/vcard; charset=utf-8`) that phones and mail clients import. Each `Contact` is a
card, so several make an address book. `name` is the name to show; `given` and `family` are its parts (when neither is
given, the first word is the given name and the rest the family name). Emails, phones and urls are texts or
`(value, type)` pairs, where the type is a text or a tuple of them (`"WORK"`, `("WORK", "VOICE")`). `photo` is the bytes of
a JPEG, PNG or GIF (anything else is a `ValueError`). The text values are escaped and the lines are folded at 75 octets
without cutting a character, and end in CRLF, as the standard asks. It takes no options, and any block that is not a
`Contact` is a `TypeError`.

### ZIP

```python
FileGenerator(FileFormat.ZIP, [
    Entry(FileGenerator(FileFormat.TXT, KeyValues(details), filename="details")),   # details.txt
    Entry(photo_bytes, "photos/ana.jpg"),
    Entry(Path("/srv/passports/ana.png"), "passports/Ana.png"),
], filename="passenger").build()
```

Each `Entry` is a file of the archive: its `content` is bytes, a text, a `GeneratedFile`, a `FileGenerator` (it is built),
a path or an open file, and its `name` is where it goes (`/` makes folders). Without a `name` the file brings its own
(a generated file, a path or a named open file); bytes and texts need one. Names are made safe (no absolute paths, no
reserved characters) and a name that goes up (`..`) is a `ValueError`. No file is written to disk: everything is built
in memory. A `Directory(path)` adds every file of a folder, keeping its tree (under `name` when you give one), for code
that still writes its files to disk.

| Option | Default | |
|---|---|---|
| `compression` | `'deflated'` | `'stored'` for files that are already compressed (images, PDFs) |
| `compresslevel` | `None` | 0-9 for `'deflated'` |
| `duplicates` | `'rename'` | a second `a.txt` is written as `a (2).txt`; `'error'` raises `ValueError` |
| `allow_empty` | `False` | an archive with no files is a `ValueError`; `True` writes an empty one |

### PDF

```python
FileGenerator(FileFormat.PDF, [Heading("Report"), Table(rows, columns)],
              title="Report", page_size="A4", margin="28mm 15mm 22mm",
              header="<b>Acme Travel</b>", footer="Page {page} of {pages}",
              watermark=Watermark(text="DRAFT")).build()
```

The pages are made from HTML by [WeasyPrint](https://weasyprint.org) (modern CSS: flexbox, `@page`, web fonts) and
put together with [pypdf](https://pypdf.readthedocs.io). Install it with `pip install "sythonlab-file-generation[pdf]"`;
WeasyPrint needs Pango on the system (see its installation guide).

What can be in the list:

- The content blocks (`Heading`, `Text`, `Lines`, `KeyValues`, `Table`, `Blank`, `PageBreak`) become a document with a
  neutral style; `Html` is your own markup (a `Template` of Django too), mixed with the others as a piece. **A whole HTML
  document** (`<!DOCTYPE html>`...) can be the only block of its pages: then it is used as it is, with its own CSS and
  its own `@page`.
- `Pdf(source, pages=None, rotate=0)` puts a PDF that already exists where it is: bytes, a path, a `GeneratedFile`, a
  `FileGenerator` or an open file. `pages='1-3,5'` (from 1; `'4-'` to the end) or a list of numbers keeps only those,
  `rotate=90` turns them. This is how PDFs are **merged**: a list of `Pdf` blocks needs no HTML at all, and
  `[Html(cover), Pdf(document), Pdf(annex)]` makes the cover and appends the rest. The bookmarks of the merged files are
  kept.

| Option | |
|---|---|
| `page_size`, `orientation` | `'A4'`, `'letter'`...; `'portrait'` or `'landscape'`. What you do not say is not changed: a document keeps its own `@page` |
| `margin` | a CSS value (`'20mm 15mm'`) or numbers in millimetres (`10`, `(25, 15)`) |
| `header`, `footer` | HTML on **every page**, at full width in the top and bottom margin (make the margin big enough). `{page}` and `{pages}` are the number of the page and the total |
| `page_numbers` | `True` (`Page {page} of {pages}`) or your text, bottom right; instead of a footer |
| `watermark` | `Watermark(text=..., image=..., opacity=0.15, angle=45, color=..., font_size=72, image_width='60%', image_opacity=None, behind=False)` (a text line can be `(text, size)`; with an image, the image goes above the lines); on **all the pages**, the merged ones included, following the size of each |
| `metadata` | dict with `title`, `author`, `subject`, `keywords`, `creator`, `producer`; the title of the generator is the default |
| `password`, `owner_password` | encrypts the file (AES-256); the first opens it, the second lets change it |
| `css` | more CSS for the pages made from HTML |
| `base_url`, `url_fetcher` | where the relative links go and the WeasyPrint fetcher that opens them |
| `variant` | a WeasyPrint PDF variant (`'pdf/a-3b'`); not with merging, watermark, metadata or password, which rewrite the file |
| `show_title` | writes the title on top of the pages made from blocks |

The page numbers of a footer count the pages of one HTML document; the pages of a merged `Pdf` are not renumbered.

With Django, the `{% static %}` and media files of the page are found by themselves (`STATIC_URL`, `MEDIA_URL` and the
static finders), and they are the only things a PDF loads besides `data:` URIs: any other URL (an external image, an
internal address, a `file:` path) is refused, so the HTML of a page cannot make the server request it (pass your own
`url_fetcher` to change that), and `DjangoFileGenerator(...).response(Disposition.INLINE)` shows the PDF in the browser.

### Excel

```python
DjangoFileGenerator(FileFormat.EXCEL, [       # FileGenerator without Django: .build(), .save(path)...
    Heading('Users'),
    Table(users, [Column('name', 'Name'), Column('total', 'Total', number_format='$#,##0.00'),
                  Column('created', 'Created', align='center')]),
], filename='users', freeze_header=True).response()
```

A `Table` is a bold, shaded header row and a row for each item; numbers are written as numbers and dates as dates
(`Column(number_format=...)` says how they look), texts as texts (never as formulas) and `None` as an empty cell. A level
1 `Heading` spans the columns of the table that follows it. `KeyValues` is the name and the value in two columns, `Lines`
and `Text` a cell per line, `Blank` empty rows. `Sheet(name, content)` starts a sheet (a name Excel does not accept is
cleaned and repeated ones are numbered); what comes before the first one goes in the sheet named `sheet_name`, the title or
the name of the file. Every column is as wide as its content (up to `max_width`), so there are no widths to set. It
uses [XlsxWriter](https://xlsxwriter.readthedocs.io): `pip install "sythonlab-file-generation[excel]"`.

| Option | Default | |
|---|---|---|
| `sheet_name` | the title | the name of the first sheet |
| `author` | | the author in the properties of the file |
| `header_color`, `title_color` | `#B4C7DC`, `#729FCF` | the shading of the headers and of the level 1 titles |
| `header_font_color`, `title_font_color` | `#000000` | the color of their text |
| `total_color` | `#E2E8F0` | the shading of a `Total` row |
| `border` | `True` | a thin border on every cell |
| `date_format`, `datetime_format` | `dd-mm-yyyy`, `dd-mm-yyyy hh:mm AM/PM` | how dates look when the `Column` says nothing |
| `freeze_header` | `False` | keeps the header of the first table in view |
| `autofilter` | `False` | filters on that header |
| `max_width` | `60` | the widest a fitted column gets |
| `margin` | `2` | the characters a fitted column has besides its widest content |

## The result: `GeneratedFile`

```python
file = generator.build()

file.content        # the bytes
file.filename       # 'report.txt'
file.content_type   # 'text/plain; charset=utf-8'
file.text           # the content as text (only for the text formats)
file.size           # bytes
file.stream()       # a new BytesIO with the content
file.save("/tmp")   # writes it (a folder or a full path) and returns its Path
```

## Django

```bash
pip install "sythonlab-file-generation[django]"      # Django 3.2 or later
```

`DjangoFileGenerator` is a `FileGenerator` that also answers with the file, so the view needs no `HttpResponse`, content
type or `Content-Disposition`:

```python
from sythonlab_file_generation import FileFormat, Lines
from sythonlab_file_generation.contrib.django import DjangoFileGenerator, Disposition

def export(request):
    generator = DjangoFileGenerator(FileFormat.TXT, Lines(lines), filename="paths")
    return generator.response()                       # a download (attachment), the default
    return generator.response(Disposition.INLINE)     # shown by the browser (text, PDF, images)
    return generator.response(status=201)
```

A page of a Django template is an `Html` block that renders when the file is generated, in the language you say:

```python
from sythonlab_file_generation.contrib.django import DjangoFileGenerator, Template

DjangoFileGenerator(FileFormat.HTML, Template("reports/export.html", {"object": obj}, request=request, language="en"),
                    filename="report").response()
```

`request` gives the template its context processors and `{% csrf_token %}`; `language` renders it with `translation.override`
(the active language is back afterwards).

With a JSON file the lazy translations (`gettext_lazy`) are written as their text. The response is a `FileResponse` with the content type of the file, its `Content-Length` and its name in
`Content-Disposition`, encoded when it has accents or other non-ASCII characters.

Without Django: `file.content` and `file.content_type` are what any framework needs.

## The formats

`FileFormat` has the formats the library can generate (today `TXT`, `JSON`, `JSONL`, `HTML`, `VCARD`, `ZIP`, `PDF` and `EXCEL`); the generator also takes their names
(`"txt"`), but the enum is what an editor completes and a typo cannot get past.

## Development

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
```
