import base64
import io

import pytest

pytest.importorskip('weasyprint')
pytest.importorskip('pypdf')

from pypdf import PdfReader

from sythonlab_file_generation import (Blank, Column, FileFormat, FileGenerator, Heading, Html, KeyValues, Lines,
                                       PageBreak, Pdf, Table, Text, Watermark)


def generate(content, **options):
    return FileGenerator(FileFormat.PDF, content, filename='doc', **options).build()


def reader(file):
    return PdfReader(io.BytesIO(file.content if hasattr(file, 'content') else file))


def pages_text(file):
    return [page.extract_text() for page in reader(file).pages]


def numbered(count):
    return Html(''.join(f'<p style="break-after:page">Page content {i}</p>' for i in range(1, count + 1)))


def test_blocks_make_a_pdf():
    file = generate([Heading('Report'), Text('Some text'), Lines(['one', 'two']), KeyValues({'Name': 'Ana'}),
                     Table([{'n': 'Luis', 'v': 3}], [Column('n', 'Name'), Column('v', 'Value', align='right')])],
                    title='Passenger report')
    assert file.filename == 'doc.pdf'
    assert file.content_type == 'application/pdf'
    assert file.content.startswith(b'%PDF')
    text = pages_text(file)[0]
    for expected in ('Report', 'Some text', 'one', 'Name', 'Ana', 'Luis'):
        assert expected in text
    assert reader(file).metadata.title == 'Passenger report'


def test_html_is_escaped_in_blocks_and_raw_in_html():
    text = pages_text(generate([Text('<b>x</b> & y'), Html('<p>real <b>bold</b></p>')]))[0]
    assert '<b>x</b> & y' in text and 'real bold' in text


def test_a_whole_document_is_used_as_it_is():
    document = '<!DOCTYPE html><html><head><title>Own</title><style>@page { size: 100mm 50mm }</style></head><body>Hi</body></html>'
    pdf = reader(generate(Html(document)))
    assert pdf.metadata.title == 'Own'
    assert round(float(pdf.pages[0].mediabox.width) / 72 * 25.4) == 100
    with pytest.raises(ValueError):
        generate([Html(document), Text('x')])


def test_page_size_orientation_and_margin():
    page = reader(generate(Text('x'), page_size='A4', orientation='landscape', margin=10)).pages[0]
    assert round(float(page.mediabox.width) / 72 * 25.4) == 297
    assert round(float(page.mediabox.height) / 72 * 25.4) == 210


def test_header_footer_and_page_numbers_on_every_page():
    file = generate(numbered(3), header='<b>ACME</b> report', footer='Page {page} of {pages}', margin='25mm 15mm')
    texts = pages_text(file)
    assert len(texts) == 3
    for number, text in enumerate(texts, 1):
        assert 'ACME report' in text
        assert f'Page {number} of 3' in text


def test_page_numbers_shortcut():
    texts = pages_text(generate(numbered(2), page_numbers=True, margin='20mm'))
    assert 'Page 1 of 2' in texts[0] and 'Page 2 of 2' in texts[1]
    assert 'Seite 2/2' in pages_text(generate(numbered(2), page_numbers='Seite {page}/{pages}', margin='20mm'))[1]
    with pytest.raises(ValueError):
        generate(numbered(2), page_numbers=True, footer='x')


def test_page_break_and_blank():
    assert len(reader(generate([Text('a'), PageBreak(), Text('b'), Blank(2)])).pages) == 2


def test_merging_pdfs_in_order():
    first = generate(numbered(2)).content
    second = generate(Html('<p>Appendix</p>')).content
    merged = generate([Text('Cover'), Pdf(first), Pdf(second)])
    texts = pages_text(merged)
    assert len(texts) == 4
    assert 'Cover' in texts[0] and 'Page content 1' in texts[1] and 'Appendix' in texts[3]


def test_only_pdfs_do_not_need_html_rendering(tmp_path):
    path = tmp_path / 'a.pdf'
    path.write_bytes(generate(numbered(3)).content)
    merged = generate([Pdf(path), Pdf(str(path)), Pdf(FileGenerator(FileFormat.PDF, Text('built')))])
    assert len(reader(merged).pages) == 7


def test_selecting_and_rotating_pages():
    source = generate(numbered(5)).content
    assert [t.strip() for t in pages_text(generate(Pdf(source, pages='1,3-4')))] == [
        'Page content 1', 'Page content 3', 'Page content 4']
    assert len(reader(generate(Pdf(source, pages='4-'))).pages) == 2
    assert len(reader(generate(Pdf(source, pages=[2, 5]))).pages) == 2
    assert reader(generate(Pdf(source, pages='1', rotate=90))).pages[0].rotation == 90
    for bad in ('0', '6', '3-2', 'x'):
        with pytest.raises(ValueError):
            generate(Pdf(source, pages=bad))
    with pytest.raises(ValueError):
        Pdf(source, rotate=45)


def test_watermark_on_every_page_including_merged_ones():
    other = generate(Html('<p>Other</p>'), page_size='A5').content
    file = generate([numbered(2), Pdf(other)], watermark=Watermark(text='DRAFT'))
    pdf = reader(file)
    assert len(pdf.pages) == 3
    for page in pdf.pages:
        assert 'DRAFT' in page.extract_text()
    assert round(float(pdf.pages[2].mediabox.width) / 72 * 25.4) == 148  # the stamp follows the size of the page


def test_image_watermark_and_validation(tmp_path):
    png = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
           b'\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0\x00\x00\x00\x00IEND\xaeB`\x82')
    image_path = tmp_path / 'logo.png'
    image_path.write_bytes(png)
    for image in (png, image_path, str(image_path)):
        assert len(reader(generate(Text('x'), watermark=Watermark(image=image))).pages) == 1
    with pytest.raises(ValueError):
        Watermark()
    with pytest.raises(ValueError):
        Watermark(text='x', opacity=2)


def test_metadata_and_password():
    file = generate(Text('x'), title='Mine', metadata={'author': 'Ana', 'subject': 'S', 'keywords': 'a,b'})
    meta = reader(file).metadata
    assert (meta.title, meta.author, meta.subject) == ('Mine', 'Ana', 'S')
    with pytest.raises(ValueError):
        generate(Text('x'), metadata={'color': 'red'})
    locked = generate(Text('secret'), password='open', owner_password='own')
    pdf = reader(locked)
    assert pdf.is_encrypted
    assert pdf.decrypt('wrong') == 0
    assert pdf.decrypt('open') > 0
    assert 'secret' in pdf.pages[0].extract_text()


def test_extra_css_and_show_title():
    file = generate(Text('x'), title='The title', show_title=True, css='p { color: red }')
    assert 'The title' in pages_text(file)[0]


def test_errors():
    with pytest.raises(ValueError):
        FileGenerator(FileFormat.PDF, []).build()
    with pytest.raises(TypeError):
        generate(Text('x'), color='red')
    with pytest.raises(TypeError):
        generate(__import__('sythonlab_file_generation').Data({'a': 1}))
    with pytest.raises(ValueError):
        generate([Text('x'), Pdf(generate(Text('y')).content)], variant='pdf/a-3b')


def test_variant_on_a_single_document():
    assert generate(Text('x'), variant='pdf/a-3b').content.startswith(b'%PDF')


def test_watermark_with_lines_of_their_own_size_and_an_image():
    image = base64.b64decode(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')
    mark = Watermark(text=[('INVOICE', 60), ('CC-1', 30)], image=image, image_opacity=0.3, opacity=0.5, angle=10)
    file = generate(Text('x'), watermark=mark)
    assert len(reader(file).pages) == 1
    assert 'INVOICE' in reader(file).pages[0].extract_text()
