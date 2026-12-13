"""PDF files: pages made from HTML (WeasyPrint), merged with existing PDFs and stamped (pypdf)."""
import base64
import io
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from .blocks import Pdf
from .files import GeneratedFile
from .html_blocks import page_of

_INSTALL = 'A PDF file needs `pip install "sythonlab-file-generation[pdf]"`'
_PAGE_NUMBERS = 'Page {page} of {pages}'
_METADATA = {'title': '/Title', 'author': '/Author', 'subject': '/Subject', 'keywords': '/Keywords',
             'creator': '/Creator', 'producer': '/Producer'}
_OPTIONS = ('page_size', 'orientation', 'margin', 'header', 'footer', 'page_numbers', 'watermark', 'metadata',
            'password', 'owner_password', 'base_url', 'url_fetcher', 'css', 'variant', 'show_title')


@dataclass
class Watermark:
    """
    A text or an image over (or behind) every page of the PDF, the pages of the PDFs that were merged included.

        Watermark(text='DRAFT')
        Watermark(text=['COPY', 'NOT VALID'], color='#b91c1c', opacity=0.12, angle=30)
        Watermark(image=logo_bytes, opacity=0.1, image_width='50%')

    Args:
        text: the text, or the lines of it; a line can be `(text, font_size)` to have its own size
        image: the bytes of an image, a path, a `data:` URI or a URL; with a text, it goes above the lines
        opacity: from 0 (invisible) to 1
        angle: degrees, counterclockwise (45 reads from the bottom left to the top right)
        color: color of the text
        font_size: size of the text in points
        image_width: width of the image, as a CSS length ('60%', '8cm')
        image_opacity: opacity of the image when it goes with a text (it is `opacity` by default)
        behind: puts it behind the page content instead of over it (it only shows where the page has no background)
    """
    text: Union[str, Sequence[str], None] = None
    image: Any = None
    opacity: float = 0.15
    angle: float = 45
    color: str = '#000000'
    font_size: float = 72
    image_width: str = '60%'
    image_opacity: Optional[float] = None
    behind: bool = False

    def __post_init__(self):
        if not self.text and self.image is None:
            raise ValueError('A watermark needs a text or an image')
        if not 0 <= self.opacity <= 1:
            raise ValueError('opacity goes from 0 to 1')


def _weasyprint():
    try:
        import weasyprint
    except ImportError as error:
        raise ImportError(_INSTALL) from error
    return weasyprint


def _pypdf():
    try:
        import pypdf
    except ImportError as error:
        raise ImportError(_INSTALL) from error
    return pypdf


def _length(value: Any) -> str:
    """A CSS length: a number is millimetres."""
    return f'{value}mm' if isinstance(value, (int, float)) else str(value)


def _margin(value: Any) -> str:
    if isinstance(value, (tuple, list)):
        return ' '.join(_length(item) for item in value)
    return _length(value)


def _tokens(markup: str) -> str:
    """`{page}` and `{pages}` of a header or a footer, as the number of the page and of the pages."""
    return markup.replace('{pages}', '<span class="sfg-pages"></span>').replace('{page}', '<span class="sfg-page"></span>')


def _markup(value: Any) -> str:
    return str(value.render() if hasattr(value, 'render') else value)


def _running(options: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """The header and the footer as HTML (the numbers of the pages included)."""
    header = options.get('header')
    footer = options.get('footer')
    numbers = options.get('page_numbers')
    if numbers:
        if footer:
            raise ValueError('Use {page} and {pages} in the footer, or page_numbers, not both')
        text = _PAGE_NUMBERS if numbers is True else str(numbers)
        footer = f'<div style="text-align:right">{text}</div>'
    return (_tokens(_markup(header)) if header else None), (_tokens(_markup(footer)) if footer else None)


def _page_css(options: Dict[str, Any], header: Optional[str], footer: Optional[str]) -> str:
    """The stylesheet of the options: it only says what was asked for, the page keeps the rest of its own."""
    page: List[str] = []
    size = options.get('page_size')
    orientation = options.get('orientation')
    if size or orientation:
        page.append('size: ' + ' '.join(part for part in (str(size or ''), str(orientation or '')) if part) + ';')
    if options.get('margin') is not None:
        page.append(f"margin: {_margin(options['margin'])};")
    if header:
        page.append('@top-center { content: element(sfg-header); width: 100%; }')
    if footer:
        page.append('@bottom-center { content: element(sfg-footer); width: 100%; }')
    css = ['@page { ' + ' '.join(page) + ' }'] if page else []
    css.append('.sfg-header { position: running(sfg-header); } .sfg-footer { position: running(sfg-footer); }')
    css.append('.sfg-page::after { content: counter(page); } .sfg-pages::after { content: counter(pages); }')
    if options.get('css'):
        css.append(str(options['css']))
    return '\n'.join(css)


def _with_running(page_html: str, header: Optional[str], footer: Optional[str]) -> str:
    extra = ''
    if header:
        extra += f'<div class="sfg-header">{header}</div>'
    if footer:
        extra += f'<div class="sfg-footer">{footer}</div>'
    if not extra:
        return page_html
    # before the content: a running element only reaches the pages that come after it
    opening = re.search(r'<body[^>]*>', page_html, re.IGNORECASE)
    if opening:
        return page_html[:opening.end()] + extra + page_html[opening.end():]
    return extra + page_html


def _render(page_html: str, css: str, options: Dict[str, Any]) -> bytes:
    weasyprint = _weasyprint()
    fetcher = {'url_fetcher': options['url_fetcher']} if options.get('url_fetcher') else {}
    document = weasyprint.HTML(string=page_html, base_url=options.get('base_url'), **fetcher)
    write = {'stylesheets': [weasyprint.CSS(string=css, **fetcher)]}
    if options.get('variant'):
        write['pdf_variant'] = options['variant']
    return document.write_pdf(**write)


def _source_bytes(source: Any) -> bytes:
    from .zip_format import _bytes_of
    if isinstance(source, str):
        source = Path(source)
    return _bytes_of(source)


def _page_indexes(pages: Any, total: int) -> Optional[List[int]]:
    """The positions (from 0) of the pages asked for as '1-3,5', '4-' or a list of numbers from 1."""
    if pages is None:
        return None
    wanted: List[int] = []
    items = [part.strip() for part in pages.split(',')] if isinstance(pages, str) else list(pages)
    for item in items:
        if isinstance(item, str):
            match = re.fullmatch(r'(\d+)(?:(-)(\d*))?', item)
            if not match:
                raise ValueError(f'{item!r} is not a page or a range of pages (use 3 or 2-5 or 4-)')
            first = int(match.group(1))
            last = (int(match.group(3)) if match.group(3) else total) if match.group(2) else first
        else:
            first = last = int(item)
        if first < 1 or last < first or last > total:
            raise ValueError(f'The pages {item!r} are out of a document of {total} pages')
        wanted.extend(range(first - 1, last))
    return wanted


def _watermark_page(watermark: Watermark, width: float, height: float, options: Dict[str, Any]) -> Any:
    """A page of the size of the ones it goes on, with the watermark in the middle."""
    import html
    content = ''
    style = ''
    if watermark.image is not None:
        opacity = watermark.opacity if watermark.image_opacity is None else watermark.image_opacity
        content += (f'<img src="{_image_source(watermark.image)}" '
                    f'style="width:{watermark.image_width};opacity:{opacity}">')
    if watermark.text:
        lines = [watermark.text] if isinstance(watermark.text, str) else list(watermark.text)
        for line in lines:
            text, size = line if isinstance(line, (tuple, list)) else (line, watermark.font_size)
            content += (f'<div style="font-size:{size}pt;opacity:{watermark.opacity}">'
                        f'{html.escape(str(text))}</div>')
        style = (f'font-family:Helvetica,Arial,sans-serif;font-size:{watermark.font_size}pt;color:{watermark.color};'
                 'font-weight:bold;text-align:center;line-height:1.1;')
    page_html = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        f'@page {{ size: {width}pt {height}pt; margin: 0 }} html, body {{ margin: 0; padding: 0 }}'
        f'.mark {{ position: absolute; left: 0; top: 0; width: {width}pt; height: {height}pt; display: flex;'
        f'flex-direction: column; align-items: center; justify-content: center;'
        f'transform: rotate({-watermark.angle}deg); {style} }}'
        f'</style></head><body><div class="mark">{content}</div></body></html>')
    pypdf = _pypdf()
    pdf = _render(page_html, '', {key: options.get(key) for key in ('base_url', 'url_fetcher')})
    return pypdf.PdfReader(io.BytesIO(pdf)).pages[0]


def _image_source(image: Any) -> str:
    if isinstance(image, str) and re.match(r'(data:|https?:|file:)', image):
        return image
    data = image if isinstance(image, (bytes, bytearray)) else Path(image).read_bytes()
    if not isinstance(image, (bytes, bytearray)):
        mime = mimetypes.guess_type(str(image))[0]
    else:
        mime = ('image/png' if data[:4] == b'\x89PNG' else 'image/jpeg' if data[:3] == b'\xff\xd8\xff'
                else 'image/gif' if data[:3] == b'GIF' else 'image/svg+xml' if b'<svg' in data[:300] else None)
    return f'data:{mime or "image/png"};base64,{base64.b64encode(data).decode("ascii")}'


def write(blocks: Iterable[Any], title: Optional[str], filename: str, options: Dict[str, Any]) -> GeneratedFile:
    """
    The writer of the 'pdf' format. The blocks that are content (Heading, Text, Lines, KeyValues, Table, Html, Blank,
    PageBreak) are made into pages from HTML; a `Pdf` block puts the pages of a PDF that exists where it is, so the same
    list makes the document and merges the others. A whole HTML document (a `Template`, say) can be the only block of
    its pages and then it is used as it is, with its own CSS.

    Options (none is needed):
        page_size, orientation: 'A4', 'letter'...; 'portrait' or 'landscape' (what the HTML does not say, nothing is
            changed)
        margin: a CSS value ('20mm 15mm') or numbers in millimetres
        header, footer: HTML for the top and the bottom of every page; `{page}` and `{pages}` are the numbers
        page_numbers: True ('Page {page} of {pages}') or your text, at the bottom right, instead of a footer
        watermark: a `Watermark`, on all the pages of the file
        metadata: dict with title, author, subject, keywords, creator, producer (the title of the generator is used
            when it is not given)
        password, owner_password: encrypts the file (AES-256); the first opens it, the second also changes it
        css: more CSS for the pages made from HTML
        base_url, url_fetcher: where the relative links of the HTML go, and the WeasyPrint fetcher that opens them
        variant: a WeasyPrint PDF variant ('pdf/a-3b'...); it cannot be combined with merging, a watermark, metadata
            or a password, that rewrite the file
        show_title: writes the title of the generator on top of the pages made from blocks (default False)
    """
    unknown = sorted(set(options) - set(_OPTIONS))
    if unknown:
        raise TypeError(f"Unknown options for a PDF file: {', '.join(unknown)}")
    blocks = list(blocks)
    if not blocks:
        raise ValueError('A PDF file needs content: blocks to make pages from, or a Pdf')
    header, footer = _running(options)
    css = _page_css(options, header, footer)
    watermark: Optional[Watermark] = options.get('watermark')
    metadata = dict(options.get('metadata') or {})
    if title and 'title' not in metadata:
        metadata['title'] = title
    unknown_metadata = sorted(set(metadata) - set(_METADATA))
    if unknown_metadata:
        raise ValueError(f"Unknown metadata: {', '.join(unknown_metadata)}")

    # Consecutive content blocks are the pages of one HTML document; each Pdf is a part of its own.
    parts: List[Tuple[str, Any]] = []
    group: List[Any] = []
    for block in blocks:
        if isinstance(block, Pdf):
            if group:
                parts.append(('html', group))
                group = []
            parts.append(('pdf', block))
        else:
            group.append(block)
    if group:
        parts.append(('html', group))

    rendered: List[Tuple[bytes, Optional[Pdf]]] = []
    for kind, content in parts:
        if kind == 'pdf':
            rendered.append((_source_bytes(content.source), content))
        else:
            page_html = _with_running(page_of(content, title, bool(options.get('show_title'))), header, footer)
            rendered.append((_render(page_html, css, options), None))

    plain = (len(rendered) == 1 and rendered[0][1] is None and not watermark and not options.get('password')
             and not options.get('metadata'))
    if plain:
        return GeneratedFile(content=rendered[0][0], filename=filename, content_type='application/pdf')
    if options.get('variant'):
        raise ValueError('variant cannot be combined with merging, a watermark, metadata or a password')

    pypdf = _pypdf()
    writer = pypdf.PdfWriter()
    for data, pdf_block in rendered:
        reader = pypdf.PdfReader(io.BytesIO(data))
        start = len(writer.pages)
        wanted = _page_indexes(pdf_block.pages, len(reader.pages)) if pdf_block else None
        if wanted is None:
            writer.append(reader)
        else:
            writer.append(reader, pages=wanted)
        if pdf_block and pdf_block.rotate:
            for page in writer.pages[start:]:
                page.rotate(pdf_block.rotate % 360)

    if watermark:
        cache: Dict[Tuple[float, float], Any] = {}
        for page in writer.pages:
            size = (round(float(page.mediabox.width), 2), round(float(page.mediabox.height), 2))
            if size not in cache:
                cache[size] = _watermark_page(watermark, size[0], size[1], options)
            page.merge_page(cache[size], over=not watermark.behind)

    writer.add_metadata({_METADATA[key]: str(value) for key, value in metadata.items() if value})
    if options.get('password'):
        try:
            writer.encrypt(user_password=options['password'], owner_password=options.get('owner_password'),
                           algorithm='AES-256')
        except ImportError as error:
            raise ImportError('A password needs `pip install "pypdf[crypto]"` (it is in the [pdf] extra)') from error
    output = io.BytesIO()
    writer.write(output)
    return GeneratedFile(content=output.getvalue(), filename=filename, content_type='application/pdf')
