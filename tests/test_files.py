import pytest

from sythonlab_file_generation import FileGenerator, GeneratedFile, Lines, safe_filename


def lines_file(lines, filename='file.txt'):
    return FileGenerator('txt', Lines(lines), filename=filename).build()


def test_the_file_name_is_made_safe():
    assert safe_filename('../../etc/passwd') == '_.._etc_passwd'
    assert '/' not in safe_filename('a/b\\c:d*e?f"g<h>i|j')
    assert safe_filename('') == 'file' and safe_filename('...') == 'file'
    assert safe_filename('ITINERARY HISTORY (123).TXT') == 'ITINERARY HISTORY (123).TXT'
    assert GeneratedFile(b'', '../x.txt', 'text/plain').filename == '_x.txt'


def test_save_into_a_folder_keeps_the_name_and_into_a_path_uses_it(tmp_path):
    file = lines_file(['a'], 'list.txt')
    assert file.save(tmp_path) == tmp_path / 'list.txt'
    assert (tmp_path / 'list.txt').read_bytes() == b'a\n'
    assert file.save(tmp_path / 'other.txt').read_bytes() == b'a\n'


def test_a_name_with_folders_cannot_leave_the_folder_it_is_saved_in(tmp_path):
    inner = tmp_path / 'inner'
    inner.mkdir()
    saved = lines_file(['x'], '../outside.txt').save(inner)
    assert saved.parent == inner and not (tmp_path / 'outside.txt').exists()


def test_stream_returns_the_content_from_its_start():
    file = lines_file(['abc'])
    stream = file.stream()
    assert stream.read() == b'abc\n' and file.stream().read(1) == b'a'


def test_text_is_only_for_text_files():
    with pytest.raises(ValueError, match='not a text file'):
        GeneratedFile(b'\x00', 'x.bin', 'application/octet-stream').text
