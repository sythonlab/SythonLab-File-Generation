"""
Django: the generator that answers with the file.

    from sythonlab_file_generation import FileFormat, Lines
    from sythonlab_file_generation.contrib.django import DjangoFileGenerator, Disposition

    def export(request):
        generator = DjangoFileGenerator(FileFormat.TXT, Lines(lines), filename='paths')
        return generator.response()                          # a download (attachment), the default
        return generator.response(Disposition.INLINE)        # shown by the browser

A page of a Django template as an HTML file, in the language you say:

        DjangoFileGenerator(FileFormat.HTML, Template('reports/export.html', {'object': obj}, language='en'),
                            filename='report').response()

Needs Django 3.2 or later (`pip install "sythonlab-file-generation[django]"`).
"""
import enum
from typing import Any, Mapping, Optional, Union

from django.http import FileResponse
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.functional import Promise

from ..blocks import Html
from ..formats import FileFormat
from ..generator import FileGenerator


class Disposition(enum.Enum):
    """What the browser does with the file."""
    ATTACHMENT = 'attachment'   # it downloads it
    INLINE = 'inline'           # it shows it in the page when it can (text, PDF, images)


class Template(Html):
    """
    An `Html` block made by a Django template when the file is generated.

    Args:
        name: the template (what `render_to_string` takes)
        context: its context
        request: the request, for the context processors and `{% csrf_token %}`
        language: renders it in this language (`'en'`) instead of the active one
    """

    def __init__(self, name: str, context: Optional[Mapping[str, Any]] = None, *, request: Any = None,
                 language: Optional[str] = None):
        self.name = name
        self.context = context
        self.request = request
        self.language = language

    def render(self) -> str:
        if self.language is None:
            return render_to_string(self.name, self.context, request=self.request)
        with translation.override(self.language):
            return render_to_string(self.name, self.context, request=self.request)

    def __repr__(self) -> str:
        return f'Template({self.name!r}, language={self.language!r})'


class DjangoFileGenerator(FileGenerator):
    """A `FileGenerator` with the Django response. Everything else is as in `FileGenerator`."""

    def _writer_options(self) -> dict:
        """A JSON file writes the lazy translations (`gettext_lazy`) as their text."""
        options = super()._writer_options()
        if self.format is FileFormat.JSON:
            extra = options.get('default')

            def default(value: Any) -> Any:
                if isinstance(value, Promise):
                    return str(value)
                if extra is None:
                    raise TypeError
                return extra(value)
            options['default'] = default
        return options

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
        response = FileResponse(file.stream(), as_attachment=disposition is Disposition.ATTACHMENT,
                                filename=file.filename, content_type=file.content_type, status=status)
        # Django 3.2 takes any text/html type for its default and replaces it with a guess from the file name, which
        # loses the charset
        response['Content-Type'] = file.content_type
        return response
