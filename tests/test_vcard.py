import base64

import pytest

from sythonlab_file_generation import Contact, FileFormat, FileGenerator, Text

PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 10


def generate(*contacts, **options):
    return FileGenerator(FileFormat.VCARD, list(contacts), filename='card', **options).build()


def test_a_card_with_everything():
    file = generate(Contact('Ana Pérez Gómez', emails=[('ana@example.com', 'WORK')],
                            phones=[('+1 555 0100', ('WORK', 'voice'))], organization='Acme', job_title='Agent',
                            urls=['https://example.com'], note='Hi'))
    assert file.text.split('\r\n') == [
        'BEGIN:VCARD', 'VERSION:3.0', 'FN:Ana Pérez Gómez', 'N:Pérez Gómez;Ana;;;', 'ORG:Acme', 'TITLE:Agent',
        'EMAIL;TYPE=WORK:ana@example.com', 'TEL;TYPE=WORK,VOICE:+1 555 0100', 'URL:https://example.com', 'NOTE:Hi',
        'END:VCARD', '']
    assert file.filename == 'card.vcf'
    assert file.content_type == 'text/vcard; charset=utf-8'


def test_name_parts_and_single_word_name():
    assert 'N:Costa;Mar;;;' in generate(Contact('Mar Costa')).text
    assert 'N:;Madonna;;;' in generate(Contact('Madonna')).text
    assert 'N:Y;X;;;' in generate(Contact('Anything', given='X', family='Y')).text


def test_values_are_escaped():
    text = generate(Contact('A', note='one, two; three\nnew\\line', organization='A;B')).text
    assert 'NOTE:one\\, two\\; three\\nnew\\\\line' in text
    assert 'ORG:A\\;B' in text


def test_long_lines_are_folded_without_cutting_characters():
    file = generate(Contact('A', note='é' * 100))
    lines = file.text.split('\r\n')
    assert all(len(line.encode('utf-8')) <= 75 for line in lines)
    unfolded = file.text.replace('\r\n ', '')
    assert 'NOTE:' + 'é' * 100 in unfolded


def test_photo_is_embedded_and_folded():
    file = generate(Contact('A', photo=PNG * 20))
    unfolded = file.text.replace('\r\n ', '')
    assert f'PHOTO;ENCODING=b;TYPE=PNG:{base64.b64encode(PNG * 20).decode()}' in unfolded
    assert all(len(line.encode('utf-8')) <= 75 for line in file.text.split('\r\n'))


def test_several_contacts_are_several_cards():
    assert generate(Contact('A'), Contact('B')).text.count('BEGIN:VCARD') == 2


def test_errors():
    with pytest.raises(ValueError):
        generate(Contact('A', photo=b'not an image'))
    with pytest.raises(ValueError):
        generate(Contact(' '))
    with pytest.raises(ValueError):
        FileGenerator(FileFormat.VCARD, []).build()
    with pytest.raises(TypeError):
        generate(Text('x'))
    with pytest.raises(TypeError):
        generate(Contact('A'), color='x')
