import dataclasses
import datetime
from decimal import Decimal

import pytest

from sythonlab_file_generation import Column, FileGenerator, KeyValues, Lines
from sythonlab_file_generation.txt import TextDocument


def lines_file(lines, filename='file.txt', *, single_line=False, **options):
    return FileGenerator('txt', Lines(lines, single_line), filename=filename, **options).build()


def key_values_file(data, filename='file.txt', *, separator=': ', align=False, skip_empty=False, **options):
    return FileGenerator('txt', KeyValues(data, separator, align, skip_empty), filename=filename, **options).build()


def text_of(document: TextDocument) -> str:
    return document.build().text


# lines

def test_lines_file_has_a_line_for_each_item_and_ends_with_a_line_break():
    file = lines_file(['/admin/ :: private', '/old/ :: removed'], 'restricted_paths.txt')
    assert file.text == '/admin/ :: private\n/old/ :: removed\n'
    assert file.filename == 'restricted_paths.txt'
    assert file.content_type == 'text/plain; charset=utf-8'
    assert file.content == file.text.encode() and file.size == len(file.content)


def test_what_is_not_text_is_shown_with_str():
    assert lines_file([1, 2.5, None, Decimal('3.10')]).text == '1\n2.5\nNone\n3.10\n'


def test_no_lines_is_an_empty_file_and_trailing_newline_can_be_turned_off():
    assert lines_file([]).content == b''
    assert lines_file(['a', 'b'], trailing_newline=False).text == 'a\nb'


def test_line_breaks_are_converted_to_the_ones_of_the_file():
    assert text_of(TextDocument().line('a\r\nb\rc')) == 'a\nb\nc\n'
    assert lines_file(['a\nb', 'c'], newline='\r\n').content == b'a\r\nb\r\nc\r\n'
    assert lines_file(['a', 'b'], newline='\r').content == b'a\rb\r'


def test_single_line_keeps_a_value_in_its_line():
    assert lines_file(['a  long\n description\r\n here'], single_line=True).text == 'a long description here\n'


def test_the_encoding_and_the_bom():
    file = lines_file(['Ñandú'], encoding='latin-1')
    assert file.content == 'Ñandú\n'.encode('latin-1') and file.content_type == 'text/plain; charset=latin-1'
    assert file.text == 'Ñandú\n'

    file = lines_file(['Ñandú'], bom=True)
    assert file.content.startswith(b'\xef\xbb\xbf') and file.content_type == 'text/plain; charset=utf-8'
    assert file.text == 'Ñandú\n'  # reading it takes the mark off

    with pytest.raises(ValueError, match='bom'):
        TextDocument(encoding='latin-1', bom=True)
    with pytest.raises(ValueError, match='newline'):
        TextDocument(newline='\n\n')


def test_a_character_the_encoding_cannot_hold_fails_instead_of_being_lost():
    with pytest.raises(UnicodeEncodeError):
        lines_file(['日本'], encoding='latin-1')


def test_blank_title_and_chaining():
    document = TextDocument().title('Passenger').blank().line('end').blank(2)
    assert text_of(document) == 'Passenger\n=========\n\nend\n\n\n'
    assert text_of(TextDocument().title('Ñandú', underline='-')) == 'Ñandú\n-----\n'
    assert text_of(TextDocument().title('Plain', underline=None)) == 'Plain\n'
    assert str(TextDocument().line('x')) == 'x\n'


# key values

def test_key_values_from_a_mapping():
    file = key_values_file({'Name': 'Ana Pérez', 'Age': 31, 'Phone': None}, 'passenger.txt', empty='-')
    assert file.text == 'Name: Ana Pérez\nAge: 31\nPhone: -\n'


def test_key_values_without_empty_text_ends_the_line_after_the_separator():
    assert key_values_file({'Phone': None}).text == 'Phone:\n'


def test_key_values_can_align_skip_empty_ones_and_change_the_separator():
    data = {'Name': 'Ana', 'Phone': None, 'Passport expiry': '2030-01-01', 'Note': ''}
    assert key_values_file(data, align=True, skip_empty=True).text == (
        'Name:            Ana\nPassport expiry: 2030-01-01\n')
    assert key_values_file({'a': 1}, separator=' = ').text == 'a = 1\n'


def test_key_values_keep_every_pair_in_one_line():
    assert key_values_file({'Reason\nto ban': 'rude\r\n  and late'}).text == 'Reason to ban: rude and late\n'


def test_key_values_show_dates_with_the_formats_of_the_document():
    data = {'day': datetime.date(2026, 12, 12), 'moment': datetime.datetime(2026, 12, 12, 17, 5, 59)}
    assert key_values_file(data).text == 'day: 2026-12-12\nmoment: 2026-12-12 17:05\n'
    assert key_values_file(data, date_format='%d-%b-%Y', datetime_format='%d/%m/%Y %H:%M:%S').text == (
        'day: 12-Dec-2026\nmoment: 12/12/2026 17:05:59\n')


@dataclasses.dataclass
class Passenger:
    name: str
    phone: str = None
    passport: str = dataclasses.field(default='', metadata={'title': 'Passport number'})
    secret: str = dataclasses.field(default='x', metadata={'hidden': True})


def test_key_values_from_a_dataclass_use_its_titles_and_leave_out_the_hidden_fields():
    assert key_values_file(Passenger('Ana', passport='A1')).text == 'name: Ana\nphone:\nPassport number: A1\n'


def test_key_values_from_a_sequence_of_pairs():
    assert key_values_file([('a', 1), ('b', 2)]).text == 'a: 1\nb: 2\n'


# table

def test_a_table_aligns_its_columns_under_the_titles():
    rows = [{'name': 'Ana Pérez', 'total': Decimal('1250.5')}, {'name': 'Luis', 'total': 9}]
    document = TextDocument().table(rows, ['name', Column('total', 'Total', align='right')])
    assert text_of(document) == (
        'name        Total\n'
        '---------  ------\n'
        'Ana Pérez  1250.5\n'
        'Luis            9\n')


def test_a_table_reads_dicts_dataclasses_objects_and_tuples_the_same_way():
    class Plain:
        name = 'Obj'

    names = TextDocument().table([{'name': 'Dict'}, Passenger('Data'), Plain()], ['name'], header=False)
    assert text_of(names) == 'Dict\nData\nObj\n'
    positions = TextDocument().table([('Tup', 4), ['Lst', 5]], [Column(0), Column(1)], header=False)
    assert text_of(positions) == 'Tup  4\nLst  5\n'


def test_a_table_column_can_be_a_function_and_have_a_format():
    rows = [{'first': 'Ana', 'last': 'Pérez', 'born': datetime.date(1990, 3, 4)}]
    columns = [Column(lambda row: f"{row['first']} {row['last']}", 'Full name'),
               Column('born', 'Born', format=lambda value: f'{value:%d-%b-%Y}')]
    assert text_of(TextDocument().table(rows, columns)) == (
        'Full name  Born\n'
        '---------  -----------\n'
        'Ana Pérez  04-Mar-1990\n')


def test_a_table_without_header_rule_or_with_other_separator_and_rule():
    rows = [{'a': 1, 'b': 2}]
    assert text_of(TextDocument().table(rows, ['a', 'b'], rule=None)) == 'a  b\n1  2\n'
    assert text_of(TextDocument().table(rows, ['a', 'b'], separator=' | ', rule='=')) == 'a | b\n= | =\n1 | 2\n'


def test_a_table_cell_stays_in_its_line_and_missing_values_use_the_empty_text():
    rows = [{'a': 'one\ntwo', 'b': None}]
    assert text_of(TextDocument(empty='-').table(rows, ['a', 'b'], header=False)) == 'one two  -\n'


def test_a_table_aligns_by_what_is_shown_not_by_the_characters():
    rows = [{'name': '日本', 'n': 1}, {'name': 'abcd', 'n': 2}, {'name': 'e\u0301e', 'n': 3}]  # wide, plain, accent
    lines = text_of(TextDocument().table(rows, ['name', 'n'], header=False)).splitlines()
    assert lines == ['日本  1', 'abcd  2', 'e\u0301e    3']


def test_a_table_needs_columns():
    with pytest.raises(ValueError, match='column'):
        TextDocument().table([], [])
    with pytest.raises(ValueError, match='align'):
        Column('a', align='middle')


def test_a_table_with_no_rows_is_just_its_titles():
    assert text_of(TextDocument().table([], ['a', 'bb'])) == 'a  bb\n-  --\n'


# all together

def test_a_document_of_several_parts():
    document = (TextDocument('report.txt', empty='-')
                .title('Report')
                .key_values({'Vendor': 'Ana', 'Phone': None})
                .blank()
                .table([{'n': 'x', 'v': 1}], ['n', Column('v', 'Value', align='right')]))
    assert text_of(document) == 'Report\n======\nVendor: Ana\nPhone: -\n\nn  Value\n-  -----\nx      1\n'
