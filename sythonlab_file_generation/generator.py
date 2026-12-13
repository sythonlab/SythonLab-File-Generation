"""FileGenerator: the one way in to every format."""
import io
from pathlib import Path
from typing import Any, Iterable, Optional, Union

from .blocks import BLOCK_TYPES, Text
from .files import GeneratedFile, safe_filename
from .formats import FileFormat, file_format, writer_for


_NOT_CONTENT = ('The content is made of blocks (Heading, Text, Lines, KeyValues, Table, Data, Html, Contact, Entry, '
                'Directory, Pdf, Sheet, Total, Note, PageBreak, Blank) or texts, not {!r}')


class FileGenerator:
    """
    Generates a file of the format you ask for from the content you give it.

        generator = FileGenerator(
            'txt',                                   # the format (a FileFormat or its name)
            title='Passenger',                       # the title of the document and the name of the file by default
            filename='passenger',                    # the extension is added when it is missing
            content=[KeyValues(passenger)],          # a block, a text or a list of them (see blocks.py)
            encoding='utf-8',                        # the options of the format
        )
        file = generator.build()          # a GeneratedFile: .content, .filename, .content_type, ...
        generator.to_buffer()             # a BytesIO at its start
        generator.to_bytes()              # the bytes
        generator.save('/tmp')            # writes the file and returns its Path

    More content can be added with `add()` before generating, and the same generator can be generated again.

    Args:
        format: the format of the file, as a FileFormat or its name ('txt')
        content: a block (Heading, Text, Lines, KeyValues, Table, Data, Html, Blank), a text (a string, as a Text
            block) or a list of them
        title: the title of the document; the formats that have one show it, and it names the file when `filename` is
            not given
        filename: the name of the file; the extension of the format is added when it does not end with it
        extension: another extension for the file ('.edi' for a text file with that name); the format and the content
            type stay the same
        options: those of the format
    """

    def __init__(self, format: Union[str, FileFormat], content: Any = (), *, title: Optional[str] = None,
                 filename: Optional[str] = None, extension: Optional[str] = None, **options: Any):
        self.format = file_format(format)
        self.title = title
        self.filename = filename
        self.extension = f".{extension.strip().lstrip('.')}" if extension and extension.strip('. ') else None
        self.options = options
        self.blocks: list = []
        self.add(content)

    def add(self, *content: Any) -> 'FileGenerator':
        """Adds blocks, lists of blocks or texts (a text is a `Text` block) after the ones it has."""
        for item in content:
            self.blocks.extend(self._as_blocks(item))
        return self

    @classmethod
    def _as_blocks(cls, item: Any) -> Iterable:
        if isinstance(item, BLOCK_TYPES):
            yield item
        elif isinstance(item, str):
            yield Text(item)
        elif isinstance(item, (bytes, bytearray)) or not hasattr(item, '__iter__'):
            raise TypeError(_NOT_CONTENT.format(item))
        else:
            for element in item:
                if not isinstance(element, (*BLOCK_TYPES, str)):
                    raise TypeError(_NOT_CONTENT.format(element))
                yield from cls._as_blocks(element)

    @property
    def full_filename(self) -> str:
        """The name of the file with the extension of the format."""
        name = safe_filename(self.filename or self.title or 'file')
        extension = self.extension or self.format.extension
        return name if name.lower().endswith(extension) else name + extension

    def build(self) -> GeneratedFile:
        """The generated file, in memory."""
        return writer_for(self.format)(self.blocks, self.title, self.full_filename, self._writer_options())

    def _writer_options(self) -> dict:
        """The options given to the writer of the format; a subclass can add its own."""
        return dict(self.options)

    def to_bytes(self) -> bytes:
        return self.build().content

    def to_buffer(self) -> io.BytesIO:
        """The file in a new BytesIO, at its start."""
        return self.build().stream()

    def save(self, path: Union[str, Path]) -> Path:
        """Writes the file: `path` is a folder (the file keeps its name inside it) or the full path of the file."""
        return self.build().save(path)

    def __repr__(self) -> str:
        return f'FileGenerator({self.format.value!r}, title={self.title!r}, filename={self.full_filename!r}, ' \
               f'blocks={len(self.blocks)})'
