import json
from decimal import Decimal

import pytest

from sythonlab_file_generation import Blank, Column, Data, FileFormat, FileGenerator, Heading, KeyValues, Lines, Table


def generate(content, **options):
    return FileGenerator(FileFormat.JSONL, content, filename='data', **options).build()


def test_a_data_list_is_one_line_per_item():
    file = generate(Data([{'a': 1}, {'b': Decimal('2.50')}]))
    assert file.text == '{"a":1}\n{"b":"2.50"}\n'
    assert file.content_type == 'application/x-ndjson'
    assert file.encoding == 'utf-8'


def test_a_data_that_is_not_a_list_is_one_line():
    assert generate(Data({'a': 1})).text == '{"a":1}\n'


def test_table_rows_and_lines():
    table = Table([{'name': 'Ana', 'age': 3}, {'name': 'Luis', 'age': 4}], [Column('name'), Column('age')])
    assert generate(table).text == '{"name":"Ana","age":3}\n{"name":"Luis","age":4}\n'
    assert generate(Lines(['x', 'y'])).text == '"x"\n"y"\n'


def test_key_values_and_blocks_one_after_the_other():
    text = generate([Heading('h'), KeyValues({'a': 1}), Blank(), Data([{'b': 2}])]).text
    assert text == '{"a":1}\n{"b":2}\n'


def test_every_record_is_on_one_line_and_utf8():
    file = generate(Data([{'text': 'línea\nnueva'}]))
    assert file.text == '{"text":"línea\\nnueva"}\n'
    assert [json.loads(line) for line in file.text.splitlines()] == [{'text': 'línea\nnueva'}]


def test_options():
    assert generate(Data([{'b': 1, 'a': 2}]), sort_keys=True, trailing_newline=False).text == '{"a":2,"b":1}'
    assert generate(Data([{'a': 'é'}]), ensure_ascii=True).text == '{"a":"\\u00e9"}\n'
    assert generate(Data([1j]), default=lambda v: [v.real, v.imag]).text == '[0.0,1.0]\n'


def test_empty_list_is_an_empty_file():
    assert generate(Data([])).text == ''


def test_unknown_option_and_unserializable():
    with pytest.raises(TypeError):
        generate(Data([1]), indent=2)
    with pytest.raises(TypeError):
        generate(Data([object()]))
    with pytest.raises(ValueError):
        generate(Data([float('nan')]))


def test_by_name():
    assert FileGenerator('.jsonl', Data([1])).full_filename.endswith('.jsonl')
