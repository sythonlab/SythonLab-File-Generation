"""
Django: the generator that answers with the file.

    from sythonlab_file_generation import FileFormat, Lines
    from sythonlab_file_generation.contrib.django import DjangoFileGenerator, Disposition

    def export(request):
        generator = DjangoFileGenerator(FileFormat.TXT, Lines(lines), filename='paths')
        return generator.response()                          # a download (attachment), the default
        return generator.response(Disposition.INLINE)        # shown by the browser

Needs Django 3.2 or later (`pip install "sythonlab-file-generation[django]"`).
"""
import enum
from typing import Union

from django.http import FileResponse

from ..generator import FileGenerator


class Disposition(enum.Enum):
    """What the browser does with the file."""
    ATTACHMENT = 'attachment'   # it downloads it
    INLINE = 'inline'           # it shows it in the page when it can (text, PDF, images)


class DjangoFileGenerator(FileGenerator):
    """A `FileGenerator` with the Django response. Everything else is as in `FileGenerator`."""

    def response(self, disposition: Union[str, Disposition] = Disposition.ATTACHMENT, *,
                 status: int = 200) -> FileResponse:
        """
        The file as a Django response, with its content type, its length and its name in `Content-Disposition`
        (names with accents or other non-ASCII characters included).

        Args:
            disposition: Disposition.ATTACHMENT (default) to download it or Disposition.INLINE to show it
            status: the HTTP status of the response
        """
        disposition = Disposition(disposition)
        file = self.build()
        return FileResponse(file.stream(), as_attachment=disposition is Disposition.ATTACHMENT,
                            filename=file.filename, content_type=file.content_type, status=status)
