"""DSM desktop window: gateway route, one-time sign-in and package metadata."""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from ofdl.dsm import DSM_PREFIX, PACKAGE_VERSION
from tests.test_dsm_service import Harness
from tools import build_spk

ROOT = Path(__file__).resolve().parents[1]
CGI = ROOT / 'spk' / 'ui' / 'session.cgi'
ROUTE = ROOT / 'spk' / 'nginx' / 'dsm.onlyfansdl.conf'


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.addCleanup(self.h.close)

    def request(self, method, path, body=None, *, port=None, gateway=True, headers=None):
        merged = {'Host': 'nas:5001'}
        if gateway:
            merged.update({'X-Forwarded-Prefix': DSM_PREFIX, 'X-Forwarded-Proto': 'https',
                           'X-Real-IP': '192.0.2.7', 'Origin': 'https://nas:5001'})
        if body is not None:
            body = json.dumps(body)
            merged['Content-Type'] = 'application/json'
        merged.update(headers or {})
        connection = http.client.HTTPConnection('127.0.0.1', port or self.h.port, timeout=10)
        try:
            connection.request(method, path, body, merged)
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read().decode('utf-8')
        finally:
            connection.close()

    def ticket(self, value='ab' * 32, age=0):
        folder = self.h.paths.tickets
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / hashlib.sha256(value.encode()).hexdigest()
        path.write_text('admin', encoding='utf-8')
        os.utime(path, (time.time() - age,) * 2)
        return value

    def test_ticket_signs_in_once_with_a_scoped_cookie(self):
        self.h.setup()
        ticket = self.ticket()
        status, headers, _ = self.request('POST', '/api/dsm-login', {'ticket': ticket})
        self.assertEqual(status, 200)
        cookie = headers['Set-Cookie']
        self.assertIn(f'Path={DSM_PREFIX}/;', cookie)
        for flag in ('ofdl_dsm_session=', 'HttpOnly', 'SameSite=Strict', 'Secure'):
            self.assertIn(flag, cookie)
        status, _, _ = self.request('GET', '/api/status', headers={'Cookie': cookie.split(';')[0]})
        self.assertEqual(status, 200)
        self.assertEqual(self.request('POST', '/api/dsm-login', {'ticket': ticket})[0], 403)

    def test_bad_tickets_are_rejected(self):
        self.h.setup()
        self.assertEqual(self.request('POST', '/api/dsm-login', {'ticket': self.ticket(age=120)})[0], 403)
        for value in ('', None, '../../data/control.sqlite3', 'cd' * 32):
            self.assertEqual(self.request('POST', '/api/dsm-login', {'ticket': value})[0], 403)
        good = self.ticket()
        self.assertEqual(self.request('POST', '/api/dsm-login', {'ticket': good}, gateway=False)[0], 403)
        self.assertEqual(self.request('POST', '/api/dsm-login', {'ticket': good},
                                      headers={'Origin': 'https://other.example'})[0], 403)
        self.assertEqual(self.request('POST', '/api/dsm-login', {'ticket': good})[0], 200)

    def test_first_password_through_dsm_needs_an_administrator(self):
        body = {'password': 'test-password-123', 'confirm': 'test-password-123'}
        self.assertEqual(self.request('POST', '/api/setup', body)[0], 403)
        self.assertEqual(self.request('POST', '/api/setup', {**body, 'ticket': self.ticket()})[0], 200)

    def test_setup_without_a_ticket_names_the_way_out(self):
        # A bare "expired or invalid" sends the user round the same loop,
        # because no ticket was ever requested. The refusal has to say what to
        # do instead, and stays free of interpolation so the client can
        # translate it.
        body = {'password': 'test-password-123', 'confirm': 'test-password-123'}
        status, _, payload = self.request('POST', '/api/setup', body)
        self.assertEqual(status, 403)
        message = json.loads(payload)['error']
        self.assertIn('DSM-Hauptmenü', message)
        # The JSON envelope is always braced; what must stay placeholder-free
        # is the message itself, so that t() can resolve it verbatim.
        self.assertIsNone(re.search(r'\{[A-Za-z_]', message), message)

    def test_an_expired_ticket_still_reads_as_expired(self):
        # Only a missing ticket gets the new wording; a stale one keeps its own.
        body = {'password': 'test-password-123', 'confirm': 'test-password-123'}
        status, _, payload = self.request('POST', '/api/setup', {**body, 'ticket': 'cd' * 32})
        self.assertEqual(status, 403)
        self.assertIn('abgelaufen', payload)

    def test_redirects_keep_the_prefix(self):
        self.h.setup()
        self.assertEqual(self.request('GET', '/setup')[1]['Location'], DSM_PREFIX + '/login')
        self.assertEqual(self.request('GET', '/setup', gateway=False)[1]['Location'], '/login')

    def test_login_lockout_is_per_browser_address(self):
        self.h.setup()
        for _ in range(5):
            self.request('POST', '/api/login', {'password': 'wrong-password'})
        good = {'password': 'test-password-123'}
        self.assertEqual(self.request('POST', '/api/login', good)[0], 429)
        self.assertEqual(self.request('POST', '/api/login', good, headers={'X-Real-IP': '192.0.2.8'})[0], 200)

    @unittest.skipUnless(os.name == 'posix', 'the CGI runs on DSM only')
    def test_cgi_ticket_is_accepted_and_limited_to_administrators(self):
        self.h.setup()
        root = self.h.root
        user = subprocess.check_output(['id', '-un'], text=True).strip()
        gid = subprocess.check_output(['id', '-g'], text=True).strip()
        auth = root / 'authenticate.cgi'
        group = root / 'group'

        def run(name=user, admin_gid=gid, **extra):
            auth.write_text(f"#!/bin/sh\nprintf '%s\\r\\n' '{name}'\n", encoding='ascii')
            auth.chmod(0o755)
            group.write_text(f'administrators:x:{admin_gid}:\n', encoding='ascii')
            env = {'PATH': os.environ['PATH'], 'REQUEST_METHOD': 'POST', 'HTTP_HOST': 'nas:5001',
                   'HTTP_ORIGIN': 'https://nas:5001', 'HTTP_X_SYNO_TOKEN': 'x',
                   'SYNOPKG_PKGVAR': str(self.h.paths.pkgvar),
                   'OFDL_AUTHENTICATE_CGI': str(auth), 'OFDL_GROUP_FILE': str(group), **extra}
            output = subprocess.run(['sh', str(CGI)], env=env, capture_output=True, check=True).stdout
            return json.loads(output.split(b'\r\n\r\n', 1)[1])

        self.assertEqual(run(name=''), {'error': 'auth'})
        self.assertEqual(run(admin_gid='59999'), {'error': 'denied'})
        self.assertEqual(run(HTTP_ORIGIN='https://other.example'), {'error': 'origin'})
        self.assertEqual(run(HTTP_X_SYNO_TOKEN=''), {'error': 'token'})
        self.assertEqual(run(REQUEST_METHOD='GET'), {'error': 'method'})
        ticket = run()['ticket']
        stored = list(self.h.paths.tickets.iterdir())
        self.assertEqual([oct(item.stat().st_mode & 0o777) for item in stored], ['0o600'])
        self.assertNotIn(ticket, stored[0].name)
        self.assertEqual(self.request('POST', '/api/dsm-login', {'ticket': ticket})[0], 200)

    @unittest.skipUnless(shutil.which('nginx'), 'nginx not installed')
    def test_shipped_route_works_in_real_nginx(self):
        self.h.setup()
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        with tempfile.TemporaryDirectory() as temp:
            os.chmod(temp, 0o755)
            route = ROUTE.read_text(encoding='utf-8').replace(':8765/', f':{self.h.port}/')
            conf = Path(temp) / 'nginx.conf'
            conf.write_text(
                f'daemon off; pid {temp}/pid; error_log stderr; events {{}}\n'
                f'http {{ access_log off; client_body_temp_path {temp}/b; proxy_temp_path {temp}/p;\n'
                f'fastcgi_temp_path {temp}/f; uwsgi_temp_path {temp}/u; scgi_temp_path {temp}/s;\n'
                f'server {{ listen 127.0.0.1:{port};\n{route}\n}} }}\n', encoding='utf-8')
            process = subprocess.Popen(['nginx', '-c', str(conf), '-p', temp], stderr=subprocess.PIPE)
            try:
                for _ in range(50):
                    with socket.socket() as check:
                        if check.connect_ex(('127.0.0.1', port)) == 0:
                            break
                    time.sleep(0.1)
                origin = {'Host': f'nas:{port}', 'Origin': f'http://nas:{port}'}

                def call(method, path, body=None, **headers):
                    return self.request(method, DSM_PREFIX + path, body, port=port, gateway=False,
                                        headers={**origin, **headers})

                self.assertEqual(call('GET', '/static/app.js')[0], 200)
                self.assertEqual(call('GET', '/setup')[1]['Location'], DSM_PREFIX + '/login')
                status, headers, _ = call('POST', '/api/dsm-login', {'ticket': self.ticket()})
                self.assertEqual(status, 200)
                cookie = headers['Set-Cookie'].split(';')[0]
                # DSM's own cookies are dropped; only the app session gets through.
                status, _, _ = call('GET', '/api/status', Cookie=f'id=dsm-secret; {cookie}')
                self.assertEqual(status, 200)
                self.assertEqual(call('GET', '/api/status', Cookie='id=dsm-secret')[0], 401)
            finally:
                process.terminate()
                process.communicate(timeout=10)


class WindowMetadataTests(unittest.TestCase):
    def test_service_is_reachable_through_dsm_only(self):
        # The package has no port of its own on the network: DSM's web server
        # proxies to a loopback listener, exactly like other DSM applications.
        script = (ROOT / 'spk/scripts/start-stop-status').read_text(encoding='utf-8')
        self.assertNotIn('0.0.0.0', script)
        self.assertIn('OFDL_BIND:-127.0.0.1', script)
        service = (ROOT / 'ofdl/dsm/service.py').read_text(encoding='utf-8')
        self.assertIn("os.environ.get('OFDL_BIND', '127.0.0.1')", service)
        # No page advertises a separate browser address any more.
        setup = (ROOT / 'web/setup.html').read_text(encoding='utf-8')
        self.assertNotIn('auth-dsm-direct', setup)
        self.assertNotIn('8765', setup)
        login = (ROOT / 'web/static/login.js').read_text(encoding='utf-8')
        self.assertNotIn('DEFAULT_PORT', login)
        self.assertNotIn('8765', login)

    def test_upgrade_wizard_can_set_a_missing_password(self):
        # The upgrade wizard used to have no password fields at all, so an
        # installation that arrived through an upgrade could never set one.
        def fields(items):
            found = []
            for item in items:
                found.append(item)
                found.extend(fields(item.get('subitems') or []))
            return found

        for name in ('upgrade_uifile', 'upgrade_uifile_ger'):
            path = ROOT / 'spk' / 'WIZARD_UIFILES' / name
            steps = json.loads(path.read_text(encoding='utf-8'))
            entries = {entry.get('key'): entry for step in steps
                       for entry in fields(step.get('items', []))}
            for key in ('wizard_app_password', 'wizard_app_password_confirm'):
                self.assertIn(key, entries, f'{name} lacks {key}')
                validator = entries[key].get('validator', {})
                self.assertIs(validator.get('allowBlank'), True, name)
                self.assertEqual(validator.get('minLength'), 10, name)

    def test_versions_and_names_match(self):
        self.assertEqual(build_spk.VERSION, PACKAGE_VERSION)
        info = build_spk.info_text('x')
        self.assertIn('dsmappname="SYNO.SDS.OnlyFansDL.Instance"', info)
        self.assertNotIn('adminurl', info)
        for key in ('instuninst', 'startstop'):
            self.assertIn(f'{key}_restart_services="nginx.service"', info)
        script = (ROOT / 'spk/ui/onlyfansdl.js').read_text(encoding='utf-8')
        config = json.loads((ROOT / 'spk/ui/config').read_text(encoding='utf-8'))
        for name in config['onlyfansdl.js']:
            self.assertIn(f'Ext.define("{name}"', script)
        self.assertIn(f'"{DSM_PREFIX}/"', script)
        self.assertIn(f'location ^~ {DSM_PREFIX}/ {{', ROUTE.read_text(encoding='utf-8'))
        resource = json.loads((ROOT / 'spk/conf/resource').read_text(encoding='utf-8'))
        entry = resource['web-config']['nginx-static-config']['enable'][0]
        self.assertEqual(entry['type'], 'dsm')
        self.assertTrue((ROOT / 'spk' / entry['relpath']).is_file())

    def test_pages_use_relative_addresses(self):
        for page in (ROOT / 'web').glob('*.html'):
            text = page.read_text(encoding='utf-8')
            self.assertNotIn('href="/', text)
            self.assertNotIn('src="/', text)


if __name__ == '__main__':
    unittest.main()
