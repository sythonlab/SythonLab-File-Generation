"""vCard files (.vcf): contact cards, readable by the address books of phones and mail clients."""
import base64
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from .blocks import Contact
from .files import GeneratedFile

_LINE_OCTETS = 75


def _escape(value: Any) -> str:
    """A text value: backslash, semicolon, comma and line breaks are escaped, as the standard asks."""
    return (str(value).replace('\\', '\\\\').replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\\n')
            .replace(';', '\\;').replace(',', '\\,'))


def _fold(line: str) -> str:
    """A line of at most 75 octets: the rest goes on following lines that begin with a space. Never cuts a character."""
    if len(line.encode('utf-8')) <= _LINE_OCTETS:
        return line
    parts: List[str] = []
    current, size = '', 0
    for char in line:
        char_size = len(char.encode('utf-8'))
        if size + char_size > _LINE_OCTETS:
            parts.append(current)
            current, size = '', 1  # the space that starts the next line takes one octet
        current += char
        size += char_size
    parts.append(current)
    return '\r\n '.join(parts)


def _typed(value: Union[str, Tuple[Any, Any]]) -> Tuple[str, str]:
    """The (value, parameter) of an email, phone or url: `'x'` or `('x', 'WORK')` or `('x', ('WORK', 'VOICE'))`."""
    if isinstance(value, (tuple, list)):
        text, types = value
        types = [types] if isinstance(types, str) else list(types or ())
        return str(text), (';TYPE=' + ','.join(str(t).upper() for t in types)) if types else ''
    return str(value), ''


def _image_type(data: bytes) -> str:
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'PNG'
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return 'GIF'
    if data[:3] == b'\xff\xd8\xff':
        return 'JPEG'
    raise ValueError('The photo of a contact must be a JPEG, PNG or GIF image')


def _split_name(name: str) -> Tuple[str, str]:
    """(given, family) of a full name: the first word is the given name and the rest the family name."""
    words = str(name).split(' ', 1)
    return (words[0], words[1]) if len(words) == 2 else (words[0], '')


def _card(contact: Contact) -> List[str]:
    if not str(contact.name).strip():
        raise ValueError('A contact needs a name')
    given, family = contact.given, contact.family
    if given is None and family is None:
        given, family = _split_name(contact.name)
    lines = ['BEGIN:VCARD', 'VERSION:3.0', f'FN:{_escape(contact.name)}',
             f'N:{_escape(family or "")};{_escape(given or "")};;;']
    if contact.organization:
        lines.append(f'ORG:{_escape(contact.organization)}')
    if contact.job_title:
        lines.append(f'TITLE:{_escape(contact.job_title)}')
    for prefix, values in (('EMAIL', contact.emails), ('TEL', contact.phones)):
        for value in values:
            text, types = _typed(value)
            lines.append(f'{prefix}{types}:{_escape(text)}')
    for value in contact.urls:
        text, types = _typed(value)
        lines.append(f'URL{types}:{text}')
    if contact.note:
        lines.append(f'NOTE:{_escape(contact.note)}')
    if contact.photo:
        lines.append(f'PHOTO;ENCODING=b;TYPE={_image_type(contact.photo)}:'
                     + base64.b64encode(contact.photo).decode('ascii'))
    lines.append('END:VCARD')
    return lines


def write(blocks: Iterable[Any], title: Optional[str], filename: str, options: Dict[str, Any]) -> GeneratedFile:
    """
    The writer of the 'vcf' format (vCard 3.0, the one every address book reads): the `Contact` blocks, one card each.
    No options. Lines end in CRLF and are folded at 75 octets; the text values are escaped.
    """
    if options:
        raise TypeError(f"Unknown options for a vCard file: {', '.join(sorted(options))}")
    contacts = list(blocks)
    for block in contacts:
        if not isinstance(block, Contact):
            raise TypeError(f'A vCard file is made of Contact blocks, it cannot show {block!r}')
    if not contacts:
        raise ValueError('A vCard file needs content: a Contact block')
    text = ''.join(_fold(line) + '\r\n' for contact in contacts for line in _card(contact))
    return GeneratedFile(content=text.encode('utf-8'), filename=filename, content_type='text/vcard; charset=utf-8',
                         encoding='utf-8')
