import pytest

from sythonlab_file_generation import Data, FileFormat, FileGenerator, Html, Lines


def generate(content, **options):
    return FileGenerator(FileFormat.HTML, content, filename='page', **options).build()


def test_an_html_block_is_the_file_as_it_is():
    markup = '<!DOCTYPE html>\n<html><body><p>Ñandú &amp; co</p></body></html>\n'
    file = generate(Html(markup))
    assert file.text == markup and file.content == markup.encode('utf-8')
    assert file.filename == 'page.html' and file.content_type == 'text/html; charset=utf-8'


def test_several_blocks_are_written_one_after_the_other():
    assert generate([Html('<p>a</p>'), Html('<p>b</p>')]).text == '<p>a</p><p>b</p>'


def test_anything_with_a_str_works_like_the_safe_strings_of_a_template_engine():
    class Safe:
        def __str__(self):
            return '<b>x</b>'

    assert generate(Html(Safe())).text == '<b>x</b>'


def test_a_different_encoding_goes_in_the_content_type():
    file = generate(Html('<p>Ñ</p>'), encoding='latin-1')
    assert file.content == '<p>Ñ</p>'.encode('latin-1') and file.content_type == 'text/html; charset=latin-1'
    assert generate(Html('x'), encoding='UTF8').content_type == 'text/html; charset=utf-8'


def test_what_is_not_html_is_an_error_and_so_is_no_content_or_an_unknown_option():
    with pytest.raises(TypeError, match='Html blocks'):
        generate([Html('<p>a</p>'), Lines(['b'])])
    with pytest.raises(TypeError, match='Html blocks'):
        generate('a text')            # a string is a Text block
    with pytest.raises(TypeError, match='Html blocks'):
        generate(Data({}))
    with pytest.raises(ValueError, match='needs content'):
        generate(())
    with pytest.raises(TypeError, match='colour'):
        generate(Html('x'), colour='red')


def test_the_name_has_the_extension():
    assert FileGenerator('html', Html('x')).full_filename == 'file.html'
    assert FileGenerator('HTML', Html('x'), filename='a.html').full_filename == 'a.html'
    assert FileFormat.HTML.extension == '.html'
