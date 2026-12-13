import base64
import json

import django
import pytest

pytest.importorskip('django')

from django.conf import settings

TEMPLATES = {
    'report.html': ('{% load i18n %}<p>{{ name }}|{% get_current_language as language %}{{ language }}|'
                    '{% trans "Close" %}</p>'),
    'csrf.html': '{{ request.path }}',
}

import tempfile
from pathlib import Path

ROOT = Path(tempfile.mkdtemp())
(ROOT / 'assets').mkdir()
(ROOT / 'media').mkdir()

if not settings.configured:
    settings.configure(
        LANGUAGE_CODE='es', USE_I18N=True, STATIC_URL='/static/', STATIC_ROOT=str(ROOT / 'static'),
        STATICFILES_DIRS=[str(ROOT / 'assets')], MEDIA_URL='/media/', MEDIA_ROOT=str(ROOT / 'media'),
        TEMPLATES=[{'BACKEND': 'django.template.backends.django.DjangoTemplates',
                    'OPTIONS': {'loaders': [('django.template.loaders.locmem.Loader', TEMPLATES)]}}])
    django.setup()

from sythonlab_file_generation import Data, FileFormat, FileGenerator, Lines
from sythonlab_file_generation.contrib.django import DjangoFileGenerator, Disposition, Template


def generator(**options):
    return DjangoFileGenerator(FileFormat.TXT, Lines(['a', 'b']), filename='paths', **options)


def body(response):
    return b''.join(response.streaming_content)


def test_the_response_is_a_download_by_default():
    response = generator().response()
    assert response.status_code == 200
    assert response['Content-Disposition'] == 'attachment; filename="paths.txt"'
    assert response['Content-Type'] == 'text/plain; charset=utf-8'
    assert response['Content-Length'] == '4'
    assert body(response) == b'a\nb\n'


def test_inline_shows_the_file_in_the_browser():
    response = generator().response(Disposition.INLINE)
    assert response['Content-Disposition'] == 'inline; filename="paths.txt"'
    assert body(response) == b'a\nb\n'


def test_the_disposition_can_be_its_name():
    assert generator().response('inline')['Content-Disposition'].startswith('inline;')
    assert generator().response('attachment')['Content-Disposition'].startswith('attachment;')
    with pytest.raises(ValueError):
        generator().response('download')


def test_a_name_with_accents_is_sent_encoded():
    response = DjangoFileGenerator('txt', Lines(['x']), filename='Informe año').response()
    assert "filename*=utf-8''Informe%20a%C3%B1o.txt" in response['Content-Disposition']


def test_the_status_and_the_options_of_the_file():
    response = DjangoFileGenerator('txt', Lines(['Ñ']), filename='x', encoding='latin-1', newline='\r\n').response(
        status=201)
    assert response.status_code == 201
    assert response['Content-Type'] == 'text/plain; charset=latin-1'
    assert body(response) == 'Ñ\r\n'.encode('latin-1')


def test_it_is_a_file_generator_with_everything_of_one():
    instance = generator()
    assert isinstance(instance, FileGenerator)
    assert instance.to_bytes() == b'a\nb\n' and instance.full_filename == 'paths.txt'


def test_a_json_response_writes_lazy_translations_as_text():
    from django.utils.functional import lazy
    lazy_text = lazy(lambda: 'Ñandú', str)()
    generator = DjangoFileGenerator(FileFormat.JSON, Data({'name': lazy_text, 'list': [lazy_text]}), filename='x')
    response = generator.response(Disposition.INLINE)
    assert response['Content-Type'] == 'application/json'
    assert response['Content-Disposition'] == 'inline; filename="x.json"'
    assert json.loads(body(response)) == {'name': 'Ñandú', 'list': ['Ñandú']}


def only_complex(value):
    if isinstance(value, complex):
        return str(value)
    raise TypeError


def test_a_json_response_keeps_the_default_of_the_caller_and_still_rejects_the_unknown():
    from decimal import Decimal
    generator = DjangoFileGenerator(FileFormat.JSON, Data({'c': 1j, 'd': Decimal('2')}), filename='x',
                                    default=only_complex)
    assert json.loads(body(generator.response())) == {'c': '1j', 'd': '2'}
    with pytest.raises(TypeError, match='not JSON serializable'):
        DjangoFileGenerator(FileFormat.JSON, Data({'c': 1j}), filename='x').response()


def test_an_html_response_from_a_template_in_the_language_it_is_asked_for():
    generator = DjangoFileGenerator(FileFormat.HTML, Template('report.html', {'name': 'Ñandú'}, language='en'),
                                    filename='report')
    response = generator.response()
    assert response['Content-Type'] == 'text/html; charset=utf-8'  # Django 3.2 replaces it by a guess
    assert response['Content-Disposition'] == 'attachment; filename="report.html"'
    assert body(response) == '<p>Ñandú|en|Close</p>'.encode('utf-8')


def test_a_template_without_a_language_uses_the_active_one():
    html = DjangoFileGenerator(FileFormat.HTML, Template('report.html', {'name': 'x'}), filename='r').build().text
    assert html.startswith('<p>x|es|')


def test_the_language_is_back_to_the_active_one_after_the_template():
    from django.utils import translation
    DjangoFileGenerator(FileFormat.HTML, Template('report.html', {'name': 'x'}, language='en'), filename='r').build()
    assert translation.get_language() != 'en'


def test_a_template_can_be_given_the_request():
    from django.test import RequestFactory
    request = RequestFactory().get('/some/path/')
    html = DjangoFileGenerator(FileFormat.HTML, Template('csrf.html', {'request': request}, request=request),
                               filename='r').build().text
    assert html == '/some/path/'


def test_a_template_is_an_html_block_and_can_go_with_others():
    from sythonlab_file_generation import Html
    template = Template('report.html', {'name': 'x'}, language='en')
    generator = DjangoFileGenerator(FileFormat.HTML, [Html('<h1>T</h1>'), template], filename='r')
    assert generator.build().text == '<h1>T</h1><p>x|en|Close</p>'
    assert repr(Template('csrf.html', language='en')) == "Template('csrf.html', language='en')"


PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
       b'\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0\x00\x00\x00\x00IEND\xaeB`\x82')


def test_a_pdf_finds_the_static_and_media_files():
    pytest.importorskip('weasyprint')
    from sythonlab_file_generation.contrib.django import _static_fetcher
    (ROOT / 'assets' / 'logo.png').write_bytes(PNG)
    (ROOT / 'media' / 'photo.png').write_bytes(PNG)
    fetcher = _static_fetcher()
    for url in ('http://django.invalid/static/logo.png', 'http://django.invalid/media/photo.png'):
        response = fetcher.fetch(url)
        assert response.read() == PNG
        assert response.headers['Content-Type'] == 'image/png'
    for url in ('http://django.invalid/static/missing.png', 'http://django.invalid/media/missing.png'):
        with pytest.raises(FileNotFoundError):
            fetcher.fetch(url)


def test_a_pdf_only_loads_data_uris_and_project_files():
    pytest.importorskip('weasyprint')
    from sythonlab_file_generation.contrib.django import _static_fetcher
    fetcher = _static_fetcher()
    assert fetcher.fetch('data:image/png;base64,' + base64.b64encode(PNG).decode()).read() == PNG
    for url in ('http://169.254.169.254/latest/meta-data', 'https://example.com/logo.png', 'file:///etc/passwd',
                'http://localhost:8000/admin/', 'ftp://example.com/a'):
        with pytest.raises(ValueError):
            fetcher.fetch(url)


def test_a_pdf_of_a_template_with_a_static_image():
    pytest.importorskip('weasyprint')
    pypdf = pytest.importorskip('pypdf')
    import io
    (ROOT / 'assets' / 'logo.png').write_bytes(PNG)
    TEMPLATES['pdf.html'] = '{% load static %}<html><body><img src="{% static \'logo.png\' %}">{{ name }}</body></html>'
    file = DjangoFileGenerator(FileFormat.PDF, Template('pdf.html', {'name': 'Ana'}), filename='ticket').build()
    page = pypdf.PdfReader(io.BytesIO(file.content)).pages[0]
    assert 'Ana' in page.extract_text()
    assert len(list(page.images)) == 1


def test_a_pdf_response():
    pytest.importorskip('weasyprint')
    response = DjangoFileGenerator(FileFormat.PDF, Lines(['x']), filename='doc').response(Disposition.INLINE)
    assert response['Content-Type'] == 'application/pdf'
    assert response['Content-Disposition'].startswith('inline')
    assert b''.join(response.streaming_content).startswith(b'%PDF')
