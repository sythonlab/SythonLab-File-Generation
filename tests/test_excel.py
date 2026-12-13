import datetime
import io
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from sythonlab_file_generation import (Blank, Column, Data, FileFormat, FileGenerator, Heading, KeyValues, Lines, Sheet,
                                       Table, Text, Total, Note, Link, Cell,
                                       Formula, Image)


def generate(content, **options):
    return FileGenerator(FileFormat.EXCEL, content, filename='report', **options).build()


def workbook(file):
    return load_workbook(io.BytesIO(file.content))


def values(sheet):
    return [[cell.value for cell in row] for row in sheet.iter_rows()]


def test_a_table_is_a_header_and_a_row_per_item():
    file = generate(Table([{'name': 'Ana', 'age': 3}, {'name': 'Luis', 'age': 4}], [Column('name', 'Passenger'), 'age']), title='People')
    assert file.filename == 'report.xlsx'
    assert file.content_type == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    sheet = workbook(file)['People']
    assert values(sheet) == [['Passenger', 'age'], ['Ana', 3], ['Luis', 4]]
    assert sheet['A1'].font.bold and sheet['A1'].fill.fgColor.rgb.endswith('B4C7DC')
    assert sheet['A1'].alignment.horizontal == 'center'


def test_numbers_dates_and_empty_values_keep_their_type():
    table = Table([[Decimal('12.5'), datetime.datetime(2026, 1, 2, 15, 30), datetime.date(2026, 1, 2), None, True]],
                  [Column(0, 'n', number_format='$#,##0.00'), Column(1, 'dt'), Column(2, 'd'), Column(3, 'x'),
                   Column(4, 'b')])
    row = workbook(generate(table))['report'][2]
    assert row[0].value == 12.5 and row[0].number_format == '$#,##0.00'
    assert row[1].value == datetime.datetime(2026, 1, 2, 15, 30) and row[1].number_format == 'dd-mm-yyyy hh:mm AM/PM'
    assert row[2].value == datetime.datetime(2026, 1, 2) and row[2].number_format == 'dd-mm-yyyy'
    assert row[3].value is None
    assert workbook(generate(Table([['']], [0])))['report']['A2'].value is None
    assert row[4].value is True


def test_a_text_that_looks_like_a_formula_stays_a_text():
    sheet = workbook(generate(Table([['=1+1', '@SUM(A1)']], [0, 1])))['report']
    assert sheet['A2'].value == '=1+1' and sheet['A2'].data_type == 's'


def test_column_format_and_alignment():
    table = Table([{'a': 1}], [Column('a', 'A', align='center', format=lambda v: f'#{v}')])
    sheet = workbook(generate(table))['report']
    assert sheet['A2'].value == '#1' and sheet['A2'].alignment.horizontal == 'center'


def test_columns_are_fitted_to_their_content():
    sheet = workbook(generate(Table([['x' * 20, 'y']], [Column(0, 'short'), Column(1, 'other')])))['report']
    assert sheet.column_dimensions['A'].width > sheet.column_dimensions['B'].width
    wide = workbook(generate(Table([['x' * 200]], [0]), max_width=30))['report']
    assert abs(wide.column_dimensions['A'].width - 30) < 1


def test_a_heading_spans_the_table_that_follows_it():
    sheet = workbook(generate([Heading('Users'), Table([[1, 2, 3]], ['a', 'b', 'c'])]))['report']
    assert 'A1:C1' in [str(item) for item in sheet.merged_cells.ranges]
    assert values(sheet)[0][0] == 'Users' and values(sheet)[1] == ['a', 'b', 'c']
    alone = workbook(generate(Heading('Only')))['report']
    assert alone['A1'].value == 'Only' and not alone.merged_cells.ranges


def test_key_values_lines_text_and_blank():
    sheet = workbook(generate([KeyValues({'Name': 'Ana', 'Empty': None}, skip_empty=True), Blank(),
                               Lines(['a  b', 'c'], single_line=True), Text('x\ny')]))['report']
    assert values(sheet) == [['Name', 'Ana'], [None, None], ['a b', None], ['c', None], ['x', None], ['y', None]]
    assert sheet['A1'].font.bold


def test_sheets_get_a_valid_unique_name():
    file = generate([Sheet('Sales: 2026/Q1', Lines(['a'])), Sheet('Sales: 2026/Q1', Lines(['b'])),
                     Sheet('x' * 40, Lines(['c']))])
    names = workbook(file).sheetnames
    assert names == ['Sales  2026 Q1', 'Sales  2026 Q1 (2)', 'x' * 31]


def test_what_comes_before_the_first_sheet_goes_in_the_default_one():
    book = workbook(generate([Lines(['first']), Sheet('Other', Lines(['second']))], sheet_name='Main'))
    assert book.sheetnames == ['Main', 'Other']
    assert book['Main']['A1'].value == 'first' and book['Other']['A1'].value == 'second'


def test_freeze_autofilter_border_and_colors():
    file = generate(Table([[1]], ['a']), freeze_header=True, autofilter=True, header_color='#FF0000', border=False)
    sheet = workbook(file)['report']
    assert sheet.freeze_panes == 'A2' and sheet.auto_filter.ref == 'A1:A2'
    assert sheet['A1'].fill.fgColor.rgb.endswith('FF0000') and sheet['A1'].border.left.style is None


def test_a_workbook_with_nothing_has_one_empty_sheet():
    assert workbook(generate([], title='Empty')).sheetnames == ['Empty']


def test_unknown_option_and_blocks_it_cannot_write():
    with pytest.raises(TypeError):
        generate(Lines(['a']), password='x')
    with pytest.raises(ValueError):
        generate(Data({'a': 1}))


def test_by_name_and_properties():
    file = FileGenerator('xlsx', Lines(['a']), title='Report', author='Ana').build()
    assert file.filename == 'Report.xlsx'
    assert workbook(file).properties.creator == 'Ana' and workbook(file).properties.title == 'Report'


def test_font_colors_of_headers_and_titles():
    sheet = workbook(generate([Heading('T'), Table([[1]], ['a'])], header_font_color='#FFFFFF',
                              title_font_color='#EEEEEE'))['report']
    assert sheet['A1'].font.color.rgb.endswith('EEEEEE') and sheet['A2'].font.color.rgb.endswith('FFFFFF')


def test_margin_of_the_fitted_columns():
    narrow = workbook(generate(Table([['x' * 10]], [Column(0, 'a')]), margin=0))['report']
    wide = workbook(generate(Table([['x' * 10]], [Column(0, 'a')]), margin=6))['report']
    assert abs(wide.column_dimensions['A'].width - narrow.column_dimensions['A'].width - 6) < 0.1


def test_a_text_with_line_breaks_wraps_in_its_cell():
    sheet = workbook(generate(Table([['a\nb', 'c']], [0, 1])))['report']
    assert sheet['A2'].alignment.wrap_text and not sheet['B2'].alignment.wrap_text


def test_a_total_row_goes_under_the_columns_of_the_table():
    table = Table([[1, 2.5], [3, 4.5]], [Column(0, 'a'), Column(1, 'b', number_format='$#,##0.00')])
    sheet = workbook(generate([table, Total([None, 7.0])], total_color='#FFFF00'))['report']
    assert values(sheet)[-1] == [None, 7.0]
    assert sheet['B4'].font.bold and sheet['B4'].number_format == '$#,##0.00'
    assert sheet['B4'].fill.fgColor.rgb.endswith('FFFF00')


def test_a_total_without_a_table_is_an_error():
    with pytest.raises(ValueError):
        generate(Total([1]))


def test_a_note_spans_the_table_and_does_not_widen_it():
    table = Table([['a', 'b', 'c']], [0, 1, 2])
    sheet = workbook(generate([table, Note('n' * 200)]))['report']
    assert [str(item) for item in sheet.merged_cells.ranges] == ['A3:C3']
    assert sheet['A3'].alignment.wrap_text and sheet['A3'].font.italic
    assert sheet.column_dimensions['A'].width < 10
    assert sheet.row_dimensions[3].height > 15


def test_grouped_columns_get_their_titles_above_the_headings():
    columns = [Column(0, 'Date'), Column(1, 'n', group=('Routes', 'A-B')), Column(2, 'm', group=('Routes', 'A-B')),
               Column(3, 'n', group=('Routes', 'B-C'))]
    sheet = workbook(generate(Table([[1, 2, 3, 4]], columns), freeze_header=True))['report']
    assert sorted(str(item) for item in sheet.merged_cells.ranges) == ['A1:A3', 'B1:D1', 'B2:C2']
    assert values(sheet) == [['Date', 'Routes', None, None], [None, 'A-B', None, 'B-C'], [None, 'n', 'm', 'n'],
                             [1, 2, 3, 4]]
    assert sheet.freeze_panes == 'A4'


def test_a_link_opens_its_address():
    cell = workbook(generate(Table([[Link('https://example.com/7', 7)]], [0])))['report']['A2']
    assert cell.value == '7' and cell.hyperlink.target == 'https://example.com/7'


def test_constant_memory_writes_the_rows_of_a_generator():
    rows = ((number, f'name {number}') for number in range(3))
    sheet = workbook(generate(Table(rows, [0, 1]), constant_memory=True, freeze_header=True))['report']
    assert values(sheet) == [['0', '1'], [0, 'name 0'], [1, 'name 1'], [2, 'name 2']]
    assert sheet.freeze_panes == 'A2' and sheet.column_dimensions['B'].width > 7


def test_constant_memory_does_not_take_grouped_columns():
    with pytest.raises(ValueError):
        generate(Table([[1]], [Column(0, 'n', group='Routes')]), constant_memory=True)


def test_cells_span_and_have_their_own_look():
    content = Table([
        (Cell('Ana', rows=2), 1, Cell(2, number_format='0')),
        (None, Cell(Link('https://example.com', 'two'), columns=2), None),
        (Cell(5, highlight=True), None, None),
    ], [Column(0, 'name'), Column(1, 'amount', number_format='$#,##0.00'), Column(2, 'count', number_format='0.00')])
    sheet = load_workbook(FileGenerator(FileFormat.EXCEL, content, filename='f').to_buffer()).active

    assert sorted(str(item) for item in sheet.merged_cells.ranges) == ['A2:A3', 'B3:C3']
    assert sheet['A2'].value == 'Ana'
    assert sheet['C2'].number_format == '0'
    assert sheet['B3'].value == 'two' and sheet['B3'].hyperlink.target == 'https://example.com'
    assert sheet['A4'].font.bold and sheet['A4'].fill.fgColor.rgb == 'FFE2E8F0'


@pytest.mark.parametrize('rows, options', [
    ([(Cell('a', rows=2),), ('b',)], {}),
    ([(Cell('a', rows=2),)], {'constant_memory': True}),
])
def test_cells_reject_what_cannot_be_written(rows, options):
    with pytest.raises(ValueError):
        FileGenerator(FileFormat.EXCEL, Table(rows, [Column(0, 'x')]), filename='f', **options).to_buffer()


def test_cell_shows_its_value_in_other_formats():
    assert str(Cell(3, rows=2)) == '3' and str(Cell(None)) == ''


def test_a_cell_colors_its_text_and_heads_several_columns():
    content = Table([(Cell('x', font_color='#C00000'), 2, 3)],
                    [Column(0, Cell('Details', columns=3)), Column(1, ''), Column(2, '')])
    sheet = load_workbook(FileGenerator(FileFormat.EXCEL, content, filename='f').to_buffer()).active

    assert [str(item) for item in sheet.merged_cells.ranges] == ['A1:C1']
    assert sheet['A1'].value == 'Details' and sheet['A1'].font.bold
    assert sheet['A2'].font.color.rgb == 'FFC00000'


def test_a_fixed_layout_keeps_its_widths_looks_pictures_and_formulas(tmp_path):
    Picture = pytest.importorskip('PIL.Image')

    logo = tmp_path / 'logo.png'
    Picture.new('RGB', (10, 10)).save(logo)
    content = Table([
        (Cell(Image(logo), columns=2, border=False), None, Cell(border=False)),
        (Cell('a long text that would widen it', bg_color='#FFFF00', font_size=8, wrap=True, height=70), 2,
         Formula('=SUM(B2:B2)')),
    ], [Column(0, width=10), Column(1), Column(2, width=20)], header=False)
    sheet = load_workbook(FileGenerator(FileFormat.EXCEL, content, filename='f').to_buffer()).active

    assert round(sheet.column_dimensions['A'].width) == 11 and round(sheet.column_dimensions['C'].width) == 21
    assert round(sheet.row_dimensions[2].height) == 70
    assert sheet['A2'].font.size == 8 and sheet['A2'].alignment.wrap_text
    assert sheet['A2'].fill.fgColor.rgb == 'FFFFFF00'
    assert sheet['C2'].value == '=SUM(B2:B2)'
    assert sheet['C1'].border.left.style is None and sheet['B2'].border.left.style == 'thin'
    assert len(sheet._images) == 1
