#!/usr/bin/env python3
"""Check that every user-visible German string can be translated.

The web UI uses German source strings as lookup keys. ``translate()`` in
``web/static/i18n.js`` resolves a key through ``EN``, then
``PLACEHOLDER_EN``, then ``ARIA_EN``, and falls back to the German original
when nothing matches. A missing entry is therefore *silent*: English users
simply see German text and nothing fails. This tool turns that silent
failure into a checkable one.

What counts as a user-visible string, mirroring the runtime exactly:

* every HTML **text node** of ``web/*.html``, trimmed — ``applyTextNodes()``
  walks text nodes and looks up ``source.trim()``;
* the ``title``, ``aria-label``, ``placeholder`` and ``alt`` attributes,
  which ``applyAttributes()`` resolves through the placeholder/ARIA maps;
* German message literals raised as ``HTTPError``, ``AppError``,
  ``SecurityError`` or ``SessionError`` in ``ofdl/``. Those reach the
  browser as ``{'error': ...}`` and ``app.js`` wraps them in ``t(message)``.

A string is covered when it is a key of ``EN``, ``window.ofdlEnglishExtras``
(``locale-catalogs.js``), ``PLACEHOLDER_EN`` or ``ARIA_EN`` — or when it is
listed in ``tools/i18n_allowlist.txt`` with a reason.

Usage::

    python3 tools/i18n_lint.py            # exit 1 when something is uncovered
    python3 tools/i18n_lint.py --report   # always exit 0, print a summary
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
ALLOWLIST = ROOT / 'tools' / 'i18n_allowlist.txt'

UMutter = set('äöüÄÖÜß')
WORD_RUN = re.compile(r'[A-Za-zÄÖÜäöüß]{3,}\s+[A-Za-zÄÖÜäöüß]{2,}')
GERMAN_SHAPE = re.compile(
    r'\b(Der|Die|Das|Den|Dem|Des|Ein|Eine|Einen|Ist|Sind|War|Bitte|Nicht|'
    r'Noch|Schon|Nur|Ungültig\w*|Kein\w*|Es|Wird|Werden|Kann|Können|Muss|'
    r'Maximal|Mindestens|Existiert|Fehlt|Gültig|Falsch|Groß|Klein|Leer|'
    r'Erneut|Gelöscht|Erstellt|Geändert|Gesperrt|Übersprungen|Unbekannt\w*)\b')

# Not prose: identifiers, paths, numbers, code samples.
SKIP = (
    re.compile(r'^[\s./\-—·…]*$'),
    re.compile(r'^[A-Za-z0-9_.\-/#]+$', re.S),          # path-ish token
    re.compile(r'^\{[^{}]*\}$'),                        # template placeholder
    re.compile(r'^https?://\S+$'),                      # bare URL
    re.compile(r'^[A-Z0-9_&·.\- ]+$'),                  # SCREAMING CASE label
    re.compile(r'^[0-9.,%€$\s]+'),                      # numbers only
)

ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f',
           'v': '\v', '0': '\0', "'": "'", '"': '"', '`': '`', '\\': '\\'}


def _unescape(text: str) -> str:
    """Resolve JavaScript string escapes without corrupting UTF-8."""
    def replace(match: re.Match) -> str:
        body = match.group(1)
        if body == 'u' or body.startswith('u{'):
            hexpart = body[2:-1] if body.startswith('u{') else body[1:]
            try:
                return chr(int(hexpart, 16))
            except ValueError:
                return match.group(0)
        if body.startswith('x'):
            try:
                return chr(int(body[1:], 16))
            except ValueError:
                return match.group(0)
        return ESCAPES.get(body, body)

    return re.sub(r'\\(u\{[0-9a-fA-F]+\}|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)',
                  replace, text)


def _plausible(text: str) -> bool:
    """True when *text* reads like a sentence a user could be shown."""
    stripped = text.strip()
    if len(stripped) < 4 or not WORD_RUN.search(stripped):
        return False
    if any(pattern.match(stripped) for pattern in SKIP):
        return False
    if stripped.count('/') >= 2 or stripped.startswith(('curl ', '$ ', './', '--')):
        return False
    if any(ch in UMutter for ch in stripped):
        return True
    return bool(GERMAN_SHAPE.search(stripped))


def _html_text_nodes(path: Path) -> list[str]:
    """Return the text nodes of one HTML file, as the runtime sees them."""
    text = path.read_text(encoding='utf-8', errors='replace')
    text = re.sub(r'<!--.*?-->', ' ', text, flags=re.S)
    text = re.sub(r'<(script|style)\b.*?</\1>', ' ', text, flags=re.S | re.I)
    # Everything between a closing '>' and the next '<' is one text node.
    return [match.group(1) for match in re.finditer(r'>([^<>]+)<', text)]


def _html_attributes(path: Path) -> list[str]:
    text = path.read_text(encoding='utf-8', errors='replace')
    found: list[str] = []
    pattern = re.compile(
        r'\b(?:title|aria-label|placeholder|alt)\s*=\s*'
        r'(?:\'([^\']*)\'|"([^"]*)"|([^\s>]+))')
    for match in pattern.finditer(text):
        found.append(next(g for g in match.groups() if g is not None))
    return found


ERROR_CALL = re.compile(r'\b(?:HTTPError|AppError|SecurityError|SessionError)\s*\(')
_STRING_START = re.compile(r'[frbu]{0,3}([\'"])')
_KEYWORD_ARG = re.compile(r'[A-Za-z_]\w*\s*=')


def _read_literal(text: str, start: int) -> tuple[str, int] | None:
    """Read one string literal beginning at *start*; return (value, end)."""
    match = _STRING_START.match(text, start)
    if match is None:
        return None
    quote = match.group(1)
    prefix_end = match.start() + match.group(0).rfind(quote) + 1
    index = prefix_end
    body: list[str] = []
    while index < len(text):
        char = text[index]
        if char == '\\':
            body.append(text[index:index + 2])
            index += 2
            continue
        if char == quote:
            return _unescape(''.join(body)), index + 1
        body.append(char)
        index += 1
    return None


def _is_keyword_argument(text: str, index: int) -> bool:
    """True when the comma at *index* introduces a ``name=`` argument."""
    lookahead = index + 1
    while lookahead < len(text) and text[lookahead] in ' \t\r\n':
        lookahead += 1
    return _KEYWORD_ARG.match(text, lookahead) is not None


def _python_strings(path: Path) -> list[str]:
    """Return the message literals raised as an error type.

    Scans by hand rather than with one large regular expression, because the
    messages are frequently written as implicitly concatenated literals split
    across several lines. Scanning stops at the first keyword argument so the
    ``vars=`` mapping is not mistaken for part of the message.
    """
    text = path.read_text(encoding='utf-8', errors='replace')
    found: list[str] = []
    for match in ERROR_CALL.finditer(text):
        index = match.end()
        depth = 1
        chunks: list[str] = []
        while index < len(text):
            char = text[index]
            if char in '([{':
                depth += 1
            elif char in ')]}':
                depth -= 1
                if depth <= 0:
                    break
            elif char == ',' and depth == 1 and _is_keyword_argument(text, index):
                break
            literal = _read_literal(text, index)
            if literal is not None:
                chunks.append(literal[0])
                index = literal[1]
                continue
            index += 1
        joined = ''.join(chunks)
        if joined:
            found.append(joined)
    return found


def _map_keys(source: str) -> set[str]:
    """Keys of a JavaScript object literal written as 'key': 'value'."""
    keys: set[str] = set()
    for match in re.finditer(r"'((?:[^'\\]|\\.)*)'\s*:\s*'", source):
        keys.add(_unescape(match.group(1)))
    for match in re.finditer(r'"((?:[^"\\]|\\.)*)"\s*:\s*"', source):
        keys.add(_unescape(match.group(1)))
    return keys


def _english_keys() -> set[str]:
    keys: set[str] = set()
    i18n = WEB / 'static' / 'i18n.js'
    if i18n.is_file():
        source = i18n.read_text(encoding='utf-8', errors='replace')
        keys |= _map_keys(source)
    extras = WEB / 'static' / 'locale-catalogs.js'
    if extras.is_file():
        keys |= _map_keys(extras.read_text(encoding='utf-8', errors='replace'))
    return keys


def _allowlisted() -> set[str]:
    if not ALLOWLIST.is_file():
        return set()
    entries: set[str] = set()
    for line in ALLOWLIST.read_text(encoding='utf-8').splitlines():
        stripped = line.split('#', 1)[0].strip()
        if stripped:
            entries.add(stripped)
    return entries


def collect() -> dict[str, set[str]]:
    candidates: dict[str, set[str]] = {}

    def add(text: str, origin: str) -> None:
        cleaned = re.sub(r'\s+', ' ', text).strip()
        if not cleaned or not _plausible(cleaned):
            return
        candidates.setdefault(cleaned, set()).add(origin)

    for html in sorted(WEB.glob('*.html')):
        for text in _html_text_nodes(html):
            add(text, f'{html.name}')
        for text in _html_attributes(html):
            add(text, f'{html.name}')

    for py in sorted((ROOT / 'ofdl').rglob('*.py')):
        for text in _python_strings(py):
            add(text, str(py.relative_to(ROOT)))

    return candidates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='i18n coverage check')
    parser.add_argument('--report', action='store_true',
                        help='print a summary and always exit 0')
    args = parser.parse_args(argv)

    candidates = collect()
    covered = _english_keys()
    allowed = _allowlisted()

    missing = {t: o for t, o in candidates.items()
               if t not in covered and t not in allowed}
    stale = {t for t in allowed if t in candidates and t in covered}

    print(f'i18n: {len(candidates)} candidate strings, '
          f'{len(candidates) - len(missing)} covered, {len(missing)} uncovered')
    for text in sorted(missing):
        print(f'  MISSING {text!r}')
        for origin in sorted(missing[text])[:3]:
            print(f'          {origin}')
    if stale:
        print(f'\n{len(stale)} allowlist entries are now covered anyway:')
        for text in sorted(stale):
            print(f'  STALE   {text!r}')

    return 0 if args.report else (1 if missing else 0)


if __name__ == '__main__':
    sys.exit(main())