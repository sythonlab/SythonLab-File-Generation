import io

import pytest

from sythonlab_file_generation import (Blank, Column, FileFormat, FileGenerator, Heading, KeyValues, Lines, Table,
                                       Text)


def test_a_txt_from_a_list_of_blocks():
    generator = FileGenerator('txt', [
        Heading('Report'),
        KeyValues({'Vendor': 'Ana', 'Phone': None}, align=True),
        Blank(),
        Heading('Detail', level=2),
        Table([{'n': 'x', 'v': 1}], ['n', Column('v', 'Value', align='right')]),
        Lines(['end']),
    ], title='Report', filename='report', empty='-')
    file = generator.build()
    assert file.filename == 'report.txt' and file.content_type == 'text/plain; charset=utf-8'
    assert file.text == (
        'Report\n======\n'
        'Vendor: Ana\nPhone:  -\n'
        '\n'
        'Detail\n------\n'
        'n  Value\n-  -----\nx      1\n'
        'end\n')


def test_the_format_can_be_a_name_in_any_case_with_or_without_a_dot_or_the_enum():
    for value in ('txt', 'TXT', '.txt', ' Txt ', FileFormat.TXT):
        assert FileGenerator(value, Lines(['a'])).format is FileFormat.TXT


def test_an_unknown_format_says_which_ones_there_are():
    with pytest.raises(ValueError, match="Unknown file format 'xyz'.*txt"):
        FileGenerator('xyz')


def test_the_file_name_comes_from_the_filename_then_the_title_then_a_default():
    assert FileGenerator('txt', filename='list').full_filename == 'list.txt'
    assert FileGenerator('txt', filename='list.TXT').full_filename == 'list.TXT'
    assert FileGenerator('txt', filename='Report v1.2').full_filename == 'Report v1.2.txt'
    assert FileGenerator('txt', title='Itinerary history (12)').full_filename == 'Itinerary history (12).txt'
    assert FileGenerator('txt', title='Title', filename='name').full_filename == 'name.txt'
    assert FileGenerator('txt').full_filename == 'file.txt'
    assert FileGenerator('txt', filename='../../etc/passwd').full_filename == '_.._etc_passwd.txt'


def test_the_title_is_written_only_when_asked():
    assert FileGenerator('txt', Lines(['a']), title='Report').build().text == 'a\n'
    assert FileGenerator('txt', Lines(['a']), title='Report', show_title=True).build().text == 'Report\n======\n\na\n'


def test_headings_by_level():
    text = FileGenerator('txt', [Heading('One'), Heading('Two', level=2), Heading('Three', level=3)]).build().text
    assert text == 'One\n===\nTwo\n---\nThree\n'


def test_the_outputs():
    generator = FileGenerator('txt', Lines(['abc']), filename='x')
    assert generator.to_bytes() == b'abc\n'
    buffer = generator.to_buffer()
    assert isinstance(buffer, io.BytesIO) and buffer.read() == b'abc\n'


def test_save_into_a_folder_or_a_path(tmp_path):
    generator = FileGenerator('txt', Lines(['abc']), filename='x')
    assert generator.save(tmp_path) == tmp_path / 'x.txt'
    assert generator.save(tmp_path / 'other.txt').read_bytes() == b'abc\n'


def test_content_can_be_added_and_the_generator_generated_again():
    generator = FileGenerator('txt', Lines(['a']))
    assert generator.build().text == 'a\n'
    generator.add(Lines(['b']), [Lines(['c']), Blank()])
    assert generator.build().text == 'a\nb\nc\n\n'
    assert len(generator.blocks) == 4


def test_the_content_has_to_be_blocks_or_texts():
    for wrong in (5, b'bytes', [5], [Lines(['a']), 5], None):
        with pytest.raises(TypeError, match='blocks'):
            FileGenerator('txt', wrong)


def test_a_string_is_a_text_block_alone_or_in_a_list():
    assert FileGenerator('txt', 'already made').build().text == 'already made\n'
    assert FileGenerator('txt', ['one', Lines(['two']), 'three']).build().text == 'one\ntwo\nthree\n'
    assert FileGenerator('txt').add('a', ['b', 'c']).build().text == 'a\nb\nc\n'


def test_a_text_keeps_its_line_breaks_and_does_not_double_the_last_one():
    assert FileGenerator('txt', Text('a\r\nb\nc')).build().text == 'a\nb\nc\n'
    assert FileGenerator('txt', Text('a\nb\n')).build().text == 'a\nb\n'
    assert FileGenerator('txt', Text('a\n\n')).build().text == 'a\n\n'      # a blank line at the end stays
    assert FileGenerator('txt', Text('a\nb'), trailing_newline=False).build().text == 'a\nb'
    assert FileGenerator('txt', Text('a\nb'), newline='\r\n').build().content == b'a\r\nb\r\n'
    assert FileGenerator('txt', Text('')).build().content == b''
    assert FileGenerator('txt', Text('\n')).build().text == '\n'
    assert FileGenerator('txt', Text(42)).build().text == '42\n'


def test_an_unknown_option_is_an_error():
    with pytest.raises(TypeError):
        FileGenerator('txt', Lines(['a']), colour='red').build()


def test_generating_does_not_use_up_the_options():
    generator = FileGenerator('txt', Lines(['a']), title='T', show_title=True)
    assert generator.build().text == generator.build().text == 'T\n=\n\na\n'


def test_repr():
    assert repr(FileGenerator('txt', Lines(['a']), filename='x')) == (
        "FileGenerator('txt', title=None, filename='x.txt', blocks=1)")


def test_another_extension_keeps_the_format():
    file = FileGenerator('txt', 'x', filename='PAX-1', extension='edi').build()
    assert file.filename == 'PAX-1.edi'
    assert file.content_type == 'text/plain; charset=utf-8'
    assert FileGenerator('txt', 'x', filename='PAX-1.edi', extension='.edi').full_filename == 'PAX-1.edi'
    assert FileGenerator('txt', 'x', filename='a', extension='').full_filename == 'a.txt'
