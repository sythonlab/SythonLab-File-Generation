import dataclasses
import datetime
import enum
import json
import uuid
from decimal import Decimal
from pathlib import PurePosixPath

import pytest

from sythonlab_file_generation import (Blank, Column, Data, FileFormat, FileGenerator, Heading, KeyValues, Lines, Table,
                                       Text)


def generate(content, **options):
    return FileGenerator(FileFormat.JSON, content, filename='data', **options).build()


def loaded(content, **options):
    return json.loads(generate(content, **options).text)


def only_complex(value):
    if isinstance(value, complex):
        return [value.real, value.imag]
    raise TypeError


class Color(enum.Enum):
    RED = 'red'


@dataclasses.dataclass
class Passenger:
    name: str
    born: datetime.date
    secret: str = dataclasses.field(default='x', metadata={'hidden': True})


def test_a_data_block_is_the_document():
    file = generate(Data({'name': 'Ana', 'age': 31, 'tags': ['a', 'b'], 'none': None, 'ok': True}))
    assert file.filename == 'data.json' and file.content_type == 'application/json'
    assert json.loads(file.text) == {'name': 'Ana', 'age': 31, 'tags': ['a', 'b'], 'none': None, 'ok': True}
    assert file.text.endswith('}\n') and '\n  "name": "Ana"' in file.text  # 2 spaces of indent by default


def test_what_json_cannot_write_by_itself():
    value = {
        'dec': Decimal('1250.50'), 'day': datetime.date(2026, 12, 12), 'moment': datetime.datetime(2026, 12, 12, 17, 5),
        'time': datetime.time(9, 30), 'color': Color.RED, 'id': uuid.UUID(int=1), 'path': PurePosixPath('/a/b'),
        'set': {3, 1, 2}, 'person': Passenger('Ana', datetime.date(1990, 3, 4)),
        'nested': [Passenger('Luis', datetime.date(2000, 1, 1))],
    }
    assert loaded(Data(value)) == {
        'dec': '1250.50', 'day': '2026-12-12', 'moment': '2026-12-12T17:05:00', 'time': '09:30:00', 'color': 'red',
        'id': '00000000-0000-0000-0000-000000000001', 'path': '/a/b', 'set': [1, 2, 3],
        'person': {'name': 'Ana', 'born': '1990-03-04'},  # the hidden field stays out
        'nested': [{'name': 'Luis', 'born': '2000-01-01'}],
    }


def test_an_unknown_type_is_an_error_unless_a_default_converts_it():
    with pytest.raises(TypeError, match='complex is not JSON serializable'):
        generate(Data({'z': 1j}))
    assert loaded(Data({'z': 1j}), default=lambda value: [value.real, value.imag]) == {'z': [0.0, 1.0]}
    # the default does not have to know everything: what it raises TypeError for goes to the built-in ones
    assert loaded(Data({'z': 1j, 'd': Decimal('1.5')}), default=only_complex) == {'z': [0.0, 1.0], 'd': '1.5'}


def test_nan_is_not_valid_json():
    with pytest.raises(ValueError):
        generate(Data({'x': float('nan')}))


def test_the_options():
    assert generate(Data({'a': 1, 'b': [1, 2]}), indent=None).text == '{"a": 1, "b": [1, 2]}\n'
    assert generate(Data({'b': 1, 'a': 2}), indent=None, sort_keys=True).text == '{"a": 2, "b": 1}\n'
    assert generate(Data([1]), indent=None, trailing_newline=False).text == '[1]'
    assert generate(Data({'n': 'Ñandú'}), indent=None).text == '{"n": "Ñandú"}\n'
    assert generate(Data({'n': 'Ñandú'}), indent=None, ensure_ascii=True).text == '{"n": "\\u00d1and\\u00fa"}\n'
    assert generate(Data({'n': 'Ñ'})).content.decode('utf-8')  # always UTF-8


def test_an_unknown_option_is_an_error():
    with pytest.raises(TypeError, match='colour'):
        generate(Data({}), colour='red')


def test_the_blocks_as_data():
    assert loaded(KeyValues({'a': 1, 'b': None, 'c': ''}, skip_empty=True)) == {'a': 1}
    assert loaded(KeyValues(Passenger('Ana', datetime.date(1990, 3, 4)))) == {'name': 'Ana', 'born': '1990-03-04'}
    assert loaded(Lines(['x', 'y'])) == ['x', 'y']
    assert loaded('already made') == 'already made'
    assert loaded(Text('t')) == 't'
    rows = [{'n': 'Ana', 'total': Decimal('1.5')}, {'n': 'Luis', 'total': 9}]
    assert loaded(Table(rows, ['n', Column('total', 'Total')])) == [{'n': 'Ana', 'total': '1.5'},
                                                                    {'n': 'Luis', 'total': 9}]
    # a column that is not a name is called by its title, or by its position
    table = Table([('Ana', 5)], [Column(0, 'Name'), Column(1)])
    assert loaded(table) == [{'Name': 'Ana', '1': 5}]


def test_several_blocks_are_a_list_and_headings_and_blanks_are_left_out():
    assert loaded([Heading('Title'), Data({'a': 1}), Blank(), Lines(['x'])]) == [{'a': 1}, ['x']]
    assert loaded([Heading('Title'), Data({'a': 1})]) == {'a': 1}


def test_a_json_file_needs_content():
    for empty in ((), [Heading('Only a title')], [Blank()]):
        with pytest.raises(ValueError, match='needs content'):
            generate(empty)


def test_the_same_content_in_txt_and_json_where_both_can_show_it():
    content = [KeyValues({'a': 1})]
    assert FileGenerator('txt', content).build().text == 'a: 1\n'
    assert FileGenerator('json', content, indent=None).build().text == '{"a": 1}\n'


def test_a_text_file_cannot_show_data():
    with pytest.raises(TypeError, match='cannot show'):
        FileGenerator('txt', Data({'a': 1})).build()


def test_the_name_has_the_extension():
    assert FileGenerator('json', Data(1)).full_filename == 'file.json'
    assert FileGenerator('JSON', Data(1), filename='x.json').full_filename == 'x.json'
    assert FileFormat.JSON.extension == '.json'
