"""The formats a file can be generated in, and the writer of each."""
import enum
from importlib import import_module
from typing import Callable, Dict, Tuple, Union


class FileFormat(enum.Enum):
    """A format of file: its value is the name used to ask for it (`FileGenerator('txt')`)."""
    TXT = 'txt'
    JSON = 'json'
    JSONL = 'jsonl'
    HTML = 'html'
    VCARD = 'vcf'
    ZIP = 'zip'
    PDF = 'pdf'
    EXCEL = 'xlsx'

    @property
    def extension(self) -> str:
        return f'.{self.value}'


# format -> (module, function) of its writer, imported when the format is used, so that a format that needs a library
# only needs it when it is asked for
_WRITERS: Dict[FileFormat, Tuple[str, str]] = {
    FileFormat.TXT: ('sythonlab_file_generation.txt', 'write'),
    FileFormat.JSON: ('sythonlab_file_generation.json_format', 'write'),
    FileFormat.JSONL: ('sythonlab_file_generation.jsonl_format', 'write'),
    FileFormat.HTML: ('sythonlab_file_generation.html_format', 'write'),
    FileFormat.VCARD: ('sythonlab_file_generation.vcard_format', 'write'),
    FileFormat.ZIP: ('sythonlab_file_generation.zip_format', 'write'),
    FileFormat.PDF: ('sythonlab_file_generation.pdf_format', 'write'),
    FileFormat.EXCEL: ('sythonlab_file_generation.excel_format', 'write'),
}


def file_format(value: Union[str, FileFormat]) -> FileFormat:
    """The format of a name ('txt', '.TXT') or of itself."""
    if isinstance(value, FileFormat):
        return value
    name = str(value).strip().lstrip('.').lower()
    try:
        return FileFormat(name)
    except ValueError:
        available = ', '.join(item.value for item in FileFormat)
        raise ValueError(f'Unknown file format {value!r}; the available ones are: {available}') from None


def writer_for(format_: FileFormat) -> Callable:
    module, function = _WRITERS[format_]
    return getattr(import_module(module), function)
