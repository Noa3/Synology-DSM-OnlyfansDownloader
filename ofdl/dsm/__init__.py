"""Native Synology DSM integration for the OnlyFans downloader.

This package is intentionally small at import time.  The long-running control
service must not import the download, API, Pillow or curl_cffi modules; those
belong to the short-lived worker process.  See ``docs/ARCHITECTURE.md``.
"""
from __future__ import annotations

SERVICE_VERSION = '2.10.0'
PACKAGE_REVISION = '11'
PACKAGE_VERSION = f'{SERVICE_VERSION}-{PACKAGE_REVISION}'
DEFAULT_PORT = 8765
# Route in DSM's own web server (spk/nginx); the desktop window uses it.
DSM_PREFIX = '/webman/3rdparty/OnlyFansDL/app'
DEFAULT_SHARE_NAME = 'OnlyFansDL'
DEFAULT_SUBFOLDER = 'OnlyFans'
JOB_KINDS = ('test_session', 'subscriptions', 'download', 'preview', 'offers_scan', 'free_renew')
ACTIVE_STATES = ('queued', 'running', 'paused')
