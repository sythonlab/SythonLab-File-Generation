import pytest

pytest.importorskip('django')

from django.conf import settings

if not settings.configured:
    settings.configure()

from sythonlab_file_generation import FileFormat, FileGenerator, Lines
from sythonlab_file_generation.contrib.django import DjangoFileGenerator, Disposition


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
