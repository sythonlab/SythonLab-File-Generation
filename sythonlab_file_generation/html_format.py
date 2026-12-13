"""HTML files: the markup you give, as the file."""
from typing import Any, Dict, Iterable, Optional

from .blocks import Html
from .files import GeneratedFile


def write(blocks: Iterable[Any], title: Optional[str], filename: str, options: Dict[str, Any]) -> GeneratedFile:
    """
    The writer of the 'html' format: the `Html` blocks one after the other, as they are (a whole document is one
    block). The only option is `encoding` ('utf-8'); the document says its own charset, so it has to match.
    """
    encoding = options.pop('encoding', 'utf-8')
    if options:
        raise TypeError(f"Unknown options for an HTML file: {', '.join(sorted(options))}")
    blocks = list(blocks)
    for block in blocks:
        if not isinstance(block, Html):
            raise TypeError(f'An HTML file is made of Html blocks, it cannot show {block!r}')
    if not blocks:
        raise ValueError('An HTML file needs content: an Html block')
    markup = ''.join(block.render() for block in blocks)
    charset = 'utf-8' if encoding.lower().replace('_', '-') in ('utf-8', 'utf8') else encoding
    return GeneratedFile(content=markup.encode(encoding), filename=filename,
                         content_type=f'text/html; charset={charset}', encoding=encoding)
