"""The result of every generator: the bytes of a file with its name and content type."""
import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union

# What a file name cannot hold on the common systems: path separators, reserved characters and control characters
_UNSAFE_FILENAME = re.compile(r'[\x00-\x1f\\/:*?"<>|]')


def safe_filename(name: str, default: str = 'file') -> str:
    """The name made safe to save: no folders, no reserved characters, never empty."""
    name = _UNSAFE_FILENAME.sub('_', str(name)).strip().strip('.')
    return name or default


@dataclass(frozen=True)
class GeneratedFile:
    """
    A generated file, in memory.

        file = FileGenerator('txt', Lines(['a', 'b']), filename='list').build()
        file.content        # the bytes
        file.filename       # 'list.txt'
        file.content_type   # 'text/plain; charset=utf-8'
        file.save('/tmp')   # writes /tmp/list.txt and returns its Path

    `filename` is made safe on creation (no folders or reserved characters), so it can be used as it is.
    """
    content: bytes
    filename: str
    content_type: str
    encoding: Optional[str] = None

    def __post_init__(self):
        object.__setattr__(self, 'filename', safe_filename(self.filename))

    @property
    def size(self) -> int:
        """The size in bytes."""
        return len(self.content)

    @property
    def text(self) -> str:
        """The content as text; only for the text formats (the ones with an `encoding`)."""
        if self.encoding is None:
            raise ValueError(f'{self.filename} is not a text file')
        return self.content.decode(self.encoding)

    def stream(self) -> io.BytesIO:
        """The content in a new file-like object, at its start."""
        return io.BytesIO(self.content)

    def save(self, path: Union[str, Path]) -> Path:
        """Writes the file. `path` is a folder (the file keeps its name inside it) or the full path of the file."""
        path = Path(path)
        if path.is_dir():
            path = path / self.filename
        path.write_bytes(self.content)
        return path
