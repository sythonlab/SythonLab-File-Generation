import io
import zipfile
from pathlib import Path

import pytest

from sythonlab_file_generation import Data, Directory, Entry, FileFormat, FileGenerator, GeneratedFile, Lines


def generate(*entries, **options):
    return FileGenerator(FileFormat.ZIP, list(entries), filename='bundle', **options).build()


def opened(file):
    return zipfile.ZipFile(io.BytesIO(file.content))


def test_bytes_text_and_folders():
    file = generate(Entry(b'abc', 'a/b.bin'), Entry('héllo', 'c.txt'))
    assert file.filename == 'bundle.zip'
    assert file.content_type == 'application/zip'
    with opened(file) as archive:
        assert archive.namelist() == ['a/b.bin', 'c.txt']
        assert archive.read('a/b.bin') == b'abc'
        assert archive.read('c.txt') == 'héllo'.encode()
        assert archive.testzip() is None


def test_generated_files_bring_their_name():
    inner = FileGenerator(FileFormat.JSON, Data({'a': 1}), filename='data')
    built = FileGenerator(FileFormat.TXT, Lines(['x']), filename='list').build()
    with opened(generate(Entry(inner), Entry(built), Entry(inner, 'x/renamed.json'))) as archive:
        assert archive.namelist() == ['data.json', 'list.txt', 'x/renamed.json']
        assert archive.read('list.txt') == b'x\n'


def test_paths_and_open_files(tmp_path):
    path = tmp_path / 'photo.png'
    path.write_bytes(b'png')
    with path.open('rb') as handle:
        file = generate(Entry(path), Entry(path, 'other/p.png'), Entry(handle, 'h.png'), Entry(io.BytesIO(b'z'), 'z.bin'))
    with opened(file) as archive:
        assert archive.namelist() == ['photo.png', 'other/p.png', 'h.png', 'z.bin']
        assert archive.read('h.png') == b'png'


def test_an_open_file_brings_its_name(tmp_path):
    path = tmp_path / 'doc.txt'
    path.write_bytes(b'd')
    with path.open('rb') as handle:
        with opened(generate(Entry(handle))) as archive:
            assert archive.namelist() == ['doc.txt']


def test_duplicates_are_renamed_or_an_error():
    with opened(generate(Entry(b'1', 'a.txt'), Entry(b'2', 'a.txt'), Entry(b'3', 'd/a.txt'), Entry(b'4', 'a.txt'))) as z:
        assert z.namelist() == ['a.txt', 'a (2).txt', 'd/a.txt', 'a (3).txt']
    with pytest.raises(ValueError):
        generate(Entry(b'1', 'a.txt'), Entry(b'2', 'a.txt'), duplicates='error')


def test_names_are_made_safe():
    with opened(generate(Entry(b'1', '/abs\\win/f:ile?.txt'), Entry(b'2', './x//y.txt'))) as archive:
        assert archive.namelist() == ['abs/win/f_ile_.txt', 'x/y.txt']
    for bad in ('../evil.txt', 'a/../../b', '', '/'):
        with pytest.raises(ValueError):
            generate(Entry(b'1', bad))


def test_compression_options():
    big = b'a' * 10000
    assert len(generate(Entry(big, 'a')).content) < 1000
    stored = generate(Entry(big, 'a'), compression='stored')
    assert len(stored.content) > 10000
    with opened(stored) as archive:
        assert archive.getinfo('a').compress_type == zipfile.ZIP_STORED
    assert len(generate(Entry(big, 'a'), compresslevel=9).content) < 1000


def test_errors():
    with pytest.raises(ValueError):
        generate(Entry(b'x'))  # bytes have no name
    with pytest.raises(TypeError):
        generate(Entry(12, 'a'))
    with pytest.raises(TypeError):
        generate(Entry(b'x', 'a'), unknown=1)
    with pytest.raises(ValueError):
        generate(Entry(b'x', 'a'), compression='rar')
    with pytest.raises(ValueError):
        FileGenerator(FileFormat.ZIP, []).build()
    with pytest.raises(TypeError):
        FileGenerator(FileFormat.ZIP, 'just a text').build()
    with pytest.raises(FileNotFoundError):
        generate(Entry(Path('/no/such/file.bin')))


def test_a_directory_keeps_its_tree(tmp_path):
    (tmp_path / 'sub').mkdir()
    (tmp_path / 'empty').mkdir()
    (tmp_path / 'a.txt').write_bytes(b'a')
    (tmp_path / 'sub' / 'b.txt').write_bytes(b'b')
    with opened(generate(Directory(tmp_path))) as archive:
        assert archive.namelist() == ['a.txt', 'sub/b.txt']
    with opened(generate(Directory(tmp_path, 'top/'), Entry(b'x', 'a.txt'))) as archive:
        assert archive.namelist() == ['top/a.txt', 'top/sub/b.txt', 'a.txt']
    with pytest.raises(NotADirectoryError):
        generate(Directory(tmp_path / 'missing'))
    with pytest.raises(ValueError):
        generate(Directory(tmp_path / 'empty'))


def test_an_empty_archive_only_when_allowed():
    with pytest.raises(ValueError):
        FileGenerator(FileFormat.ZIP, []).build()
    file = FileGenerator(FileFormat.ZIP, [], allow_empty=True).build()
    with opened(file) as archive:
        assert archive.namelist() == []
