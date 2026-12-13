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

A PDF finds the `{% static %}` and media files of the page by itself (`STATIC_URL`, `MEDIA_URL`, the finders), so the
HTML of a Django template needs nothing else:

        DjangoFileGenerator(FileFormat.PDF, Template('billing/ticket.html', {'payment': payment}),
                            filename='ticket', page_size='A4').response(Disposition.INLINE)

Needs Django 3.2 or later (`pip install "sythonlab-file-generation[django]"`).
"""
import enum
import mimetypes
import os
from typing import Any, Mapping, Optional, Union

from django.conf import settings
from django.contrib.staticfiles import finders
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


_PDF_BASE_URL = 'http://django.invalid/'
_fetcher_class = None


def _static_fetcher() -> Any:
    """A WeasyPrint fetcher that opens the static and media files of the project from disk (made when first needed)."""
    global _fetcher_class
    if _fetcher_class is None:
        from urllib.parse import unquote, urlparse
        from weasyprint.urls import URLFetcher, URLFetcherResponse

        class DjangoURLFetcher(URLFetcher):
            """Only `data:` URIs and the files under STATIC_URL and MEDIA_URL (read from the disk) are loaded: any other URL
            is refused, so the HTML of a page cannot make the server request an address (SSRF) or read a local file."""

            @staticmethod
            def _path_of(url: str) -> Optional[str]:
                """The file of the project a URL of the page stands for, None for any other URL."""
                parsed = urlparse(url)
                if parsed.netloc and parsed.netloc != urlparse(_PDF_BASE_URL).netloc:
                    return None
                path = unquote(parsed.path)
                for prefix, root, use_finders in ((urlparse(settings.MEDIA_URL).path, settings.MEDIA_ROOT, False),
                                                  (urlparse(settings.STATIC_URL).path, settings.STATIC_ROOT, True)):
                    if not prefix or not path.startswith(prefix):
                        continue
                    relative = path[len(prefix):]
                    found = finders.find(relative) if use_finders else None
                    if isinstance(found, (list, tuple)):
                        found = found[0] if found else None
                    candidate = found or (os.path.join(str(root), relative) if root else None)
                    if candidate and os.path.isfile(candidate):
                        return candidate
                    raise FileNotFoundError(f'{url} is not a file of the project')
                return None

            def fetch(self, url, headers=None):
                path = self._path_of(url)
                if path is None:
                    if str(url).lower().startswith('data:'):
                        return super().fetch(url, headers)
                    raise ValueError(f'{url} is not a data URI nor a static or media file of the project')
                content_type = mimetypes.guess_type(path)[0] or 'application/octet-stream'
                return URLFetcherResponse(url, open(path, 'rb'), {'Content-Type': content_type})

        _fetcher_class = DjangoURLFetcher
    return _fetcher_class()


class DjangoFileGenerator(FileGenerator):
    """A `FileGenerator` with the Django response. Everything else is as in `FileGenerator`."""

    def _writer_options(self) -> dict:
        """A JSON file writes the lazy translations as text; a PDF finds the static and media files."""
        options = super()._writer_options()
        if self.format is FileFormat.PDF:
            options.setdefault('base_url', _PDF_BASE_URL)
            if 'url_fetcher' not in options:
                options['url_fetcher'] = _static_fetcher()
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
