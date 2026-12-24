# DSM desktop window and session import

## DSM desktop window (since 2.9.0-10)

```
DSM desktop: SYNO.SDS.AppWindow (spk/ui/onlyfansdl.js)
  └─ iframe /webman/3rdparty/OnlyFansDL/app/   same origin as DSM
       └─ DSM nginx (spk/nginx/dsm.onlyfansdl.conf) ─► 127.0.0.1:8765
```

- The `web-config` resource worker includes the route in DSM's server block while
  the package runs. This needs DSM 7.2 and restarts DSM's nginx whenever the
  package is installed, started or stopped; open DSM transfers may be interrupted.
- The window is only a view. Jobs belong to the package service and continue when
  the window is closed. If the service is stopped, the window says so and
  reconnects by itself.
- **Sign-in:** `spk/ui/session.cgi` asks DSM's `authenticate.cgi` who is signed in.
  Members of `administrators` get a random ticket that works once, for 60 seconds;
  only its hash is stored in the private package folder. The service exchanges it
  for its own cookie, limited to the window's path. Everyone else, and any failure,
  gets the normal web password form.
- **Exposure:** the login page is now reachable wherever DSM is reachable. Failed
  passwords are limited per client address, DSM cookies are not passed to the
  service, and choosing the first password through DSM requires an administrator.
- `X-Frame-Options: SAMEORIGIN` and the content security policy are unchanged.

**Not yet verified on DSM hardware.** The route is tested in real nginx, and the
window in a simulated desktop. The service binds `127.0.0.1` only, so the route
is the only way in; if the window does not work, restart the package and check
`service.log`.

References: [web-config worker](https://help.synology.com/developer-guide/resource_acquisition/web_config.html),
[DSM authentication](https://help.synology.com/developer-guide/integrate_dsm/web_authentication.html).
The same technique is used by [synology-docker-bridge](https://github.com/moritzfl/synology-docker-bridge).

## Simplest current session import

1. Open OnlyFans in your normal browser and sign in there, including 2FA.
2. Developer tools → Network → an `/api2/v2/` request → Copy as cURL (bash).
3. Paste into Session → Import → Test session.

Alternatively load your own HAR/JSON/cURL export through the file picker, review
and press Import. Selecting a file alone sends nothing to the NAS. Prefer a
single cURL request: full HAR exports may contain unrelated secrets or redact
the required authentication headers. Never execute the copied command.

Cookies are credentials. Do not share cURL/HAR/session files. Remove exports
after importing. The app never requests your OnlyFans password or 2FA code.

## Why not a login iframe with automatic capture?

The browser's same-origin policy prevents a NAS page from reading an OnlyFans
tab/iframe, its network requests or cookies. HttpOnly cookies are not available
to ordinary page scripts. The site may additionally disallow framing. A login
window alone therefore cannot provide the requested automatic session import.

Potential future option: a small, separately reviewed browser extension with
explicit OnlyFans-only permissions, user-triggered capture, a preview of fields
to transfer, and explicit confirmation of the NAS destination over HTTPS. No
silent cookie access, wildcard permissions or automatic background transfer.
This needs a separate implementation and browser-specific testing; it is not
part of this release. A remote browser on the NAS would add substantial RAM,
browser-profile secrets and maintenance, contrary to the small-runtime goal.

## Storage consent and old folders

2.8.0-5 creates no shared folders and uses no library until the user explicitly
saves an existing path. Older automatically created shares are **not deleted**.
Synology's data-share worker specifies `Release(): Does nothing` to preserve
personal data: [official documentation](https://help.synology.com/developer-guide/resource_acquisition/data_share.html).

If `/volume1/OnlyFans` and `/volume1/OnlyFansDL` are unwanted, inspect/back up
their contents, stop the old package, upgrade, and remove those specific shares
in DSM Control Panel → Shared Folder. **Deleting a share deletes its contents.**
No cleanup routine in the update deletes user data or guesses whether a share
is safe to remove. Grant only the chosen share to `sc-onlyfansdl`, then save its
library path in Settings. Old grants can be revoked manually in DSM.
