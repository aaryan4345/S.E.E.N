"""Turn uploaded bytes into text, rejecting binaries, archives and undecodable input."""

from __future__ import annotations

import codecs

from app.parsing.models import ParseError, ParseErrorCode

_ZIP_MAGIC = b"PK\x03\x04"


def decode_export(data: bytes) -> str:
    if not data.strip():
        raise ParseError(ParseErrorCode.EMPTY, "The file is empty.")
    if data.startswith(_ZIP_MAGIC):
        raise ParseError(
            ParseErrorCode.ZIP,
            "This is a .zip archive. Unzip it and upload the chat .txt file inside "
            "(often named _chat.txt).",
        )

    if data.startswith(codecs.BOM_UTF8):
        text = _decode(data[len(codecs.BOM_UTF8) :], "utf-8")
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = _decode(data, "utf-16")
    elif _looks_like_utf16_without_bom(data):
        text = _decode(data, "utf-16-le" if data[1:2] == b"\x00" else "utf-16-be")
    else:
        if b"\x00" in data:
            raise ParseError(ParseErrorCode.BINARY, "This file is not a text file.")
        text = _decode(data, "utf-8")

    if "\x00" in text:
        raise ParseError(ParseErrorCode.BINARY, "This file is not a text file.")
    if not text.strip():
        raise ParseError(ParseErrorCode.EMPTY, "The file is empty.")
    # Normalise newlines; WhatsApp on Windows/iOS may use CRLF or CR.
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _decode(data: bytes, encoding: str) -> str:
    try:
        return data.decode(encoding)
    except UnicodeDecodeError as exc:
        raise ParseError(
            ParseErrorCode.ENCODING,
            "The file's text encoding isn't supported. Export the chat again from WhatsApp "
            "and upload the original .txt file.",
        ) from exc


def _looks_like_utf16_without_bom(data: bytes) -> bool:
    """UTF-16 text of mostly-ASCII content has a NUL in every other byte."""
    sample = data[:400]
    if len(sample) < 8:
        return False
    even_nuls = sample[0::2].count(0)
    odd_nuls = sample[1::2].count(0)
    half = len(sample) // 2
    return max(even_nuls, odd_nuls) > half * 0.6 and min(even_nuls, odd_nuls) < half * 0.1
