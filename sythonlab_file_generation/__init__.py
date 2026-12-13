"""Sython Lab File Generation: files built from plain data structures or dataclasses, in one call."""
from importlib import metadata

from .blocks import (Blank, Contact, Data, Directory, Entry, Heading, Html, KeyValues, Lines, Note, PageBreak, Pdf, Sheet,
                     Table, Text, Total)
from .data import Cell, Column, Formula, Image, Link
from .files import GeneratedFile, safe_filename
from .formats import FileFormat
from .generator import FileGenerator
from .pdf_format import Watermark

try:
    __version__ = metadata.version('sythonlab-file-generation')
except metadata.PackageNotFoundError:  # running from a checkout that is not installed
    __version__ = '0.0.0'

__all__ = ['Blank', 'Cell', 'Column', 'Contact', 'Data', 'Directory', 'Entry', 'FileFormat', 'FileGenerator', 'Formula',
           'GeneratedFile',
           'Heading', 'Html', 'Image', 'KeyValues', 'Lines', 'Link', 'Note', 'PageBreak', 'Pdf', 'Sheet', 'Table', 'Text', 'Total', 'Watermark',
           'safe_filename']
