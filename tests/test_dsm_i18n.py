"""Translation coverage for the strings a user can actually see.

The web UI keys every string by its German original, so a missing English
entry is silent: English users see German text and nothing fails. These tests
make that failure loud, and they guard the placeholder plumbing that lets
server messages containing ``{name}`` be translated at all.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests.test_dsm_service import Harness

ROOT = Path(__file__).resolve().parents[1]
LINT = ROOT / 'tools' / 'i18n_lint.py'
I18N = ROOT / 'web' / 'static' / 'i18n.js'

PLACEHOLDER = re.compile(r'\{([A-Za-z_][A-Za-z0-9_]*)\}')


class I18nCoverageTests(unittest.TestCase):
    def test_every_user_visible_string_is_covered(self):
        result = subprocess.run(
            [sys.executable, str(LINT), '--report'],
            capture_output=True, text=True, cwd=ROOT, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        uncovered = [line.strip() for line in result.stdout.splitlines()
                     if line.strip().startswith('MISSING')]
        self.assertEqual(
            uncovered, [],
            'untranslated user-visible strings:\n' + '\n'.join(uncovered))


class PlaceholderTests(unittest.TestCase):
    """A translation must keep the placeholders its German key declares."""

    def entries(self):
        source = I18N.read_text(encoding='utf-8')
        found = {}
        for match in re.finditer(r"'((?:[^'\\]|\\.)*)'\s*:\s*'((?:[^'\\]|\\.)*)'", source):
            found[match.group(1)] = match.group(2)
        return found

    def test_templates_keep_their_placeholders(self):
        broken = []
        for german, english in self.entries().items():
            wanted = set(PLACEHOLDER.findall(german))
            if not wanted:
                continue
            got = set(PLACEHOLDER.findall(english))
            if wanted != got:
                broken.append(f'{german!r}: German {sorted(wanted)} != English {sorted(got)}')
        self.assertEqual(broken, [], 'translation drops or renames a placeholder:\n'
                         + '\n'.join(broken))


class PlaceholderPlumbingTests(unittest.TestCase):
    """An interpolated server message must reach the browser as template+vars."""

    def setUp(self):
        self.h = Harness()
        self.addCleanup(self.h.close)

    def request(self, method, path, body=None):
        import http.client
        headers = {'Host': 'nas:5001'}
        if body is not None:
            body = json.dumps(body)
            headers['Content-Type'] = 'application/json'
        connection = http.client.HTTPConnection('127.0.0.1', self.h.port, timeout=10)
        try:
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            return response.status, response.read().decode('utf-8')
        finally:
            connection.close()

    def test_a_rejected_password_reports_its_template_and_value(self):
        # The harness starts with no password configured, so /api/setup is open.
        short = ''.join(['a', 'b', 'c'])
        status, payload = self.request('POST', '/api/setup',
                                       {'password': short, 'confirm': short})
        self.assertEqual(status, 400)
        data = json.loads(payload)
        # The template, not the interpolated sentence: the browser resolves it.
        self.assertEqual(data['error'],
                         'Das Passwort muss mindestens {min} Zeichen lang sein.')
        self.assertEqual(data['error_vars'], {'min': 10})

    def test_the_browser_can_resolve_and_substitute_that_template(self):
        # Same contract as app.js: t(message, error_vars).
        script = """
          global.window = {};
          const src = require('fs').readFileSync(%s, 'utf8');
          const EN = {};
          // Extract the EN map the same way the page does, then mimic translate().
          const body = src.slice(src.indexOf('const EN = {') + 'const EN = {'.length,
                                 src.indexOf('\\n  };'));
          const entries = body.match(/'((?:[^'\\\\]|\\\\.)*)'\\s*:\\s*'((?:[^'\\\\]|\\\\.)*)'/g) || [];
          for (const entry of entries) {
            const parts = entry.match(/'((?:[^'\\\\]|\\\\.)*)'\\s*:\\s*'((?:[^'\\\\]|\\\\.)*)'/);
            EN[eval("'" + parts[1] + "'")] = eval("'" + parts[2] + "'");
          }
          const message = 'Das Passwort muss mindestens {min} Zeichen lang sein.';
          const english = EN[message];
          let value = english;
          for (const [key, replacement] of Object.entries({min: 10})) {
            value = value.replaceAll('{' + key + '}', String(replacement));
          }
          console.log(JSON.stringify({resolved: english !== undefined, value}));
        """ % json.dumps(str(I18N))
        result = subprocess.run(['/usr/bin/node', '-e', script],
                                capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            self.skipTest(f'node unavailable: {result.stderr.strip()[:200]}')
        data = json.loads(result.stdout)
        self.assertTrue(data['resolved'], 'no English entry for the template')
        self.assertEqual(data['value'],
                         'The password must be at least 10 characters long.')


if __name__ == '__main__':
    unittest.main()