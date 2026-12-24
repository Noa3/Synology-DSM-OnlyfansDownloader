#!/bin/sh
# Sign-in for the DSM desktop window. DSM runs this as the package account.
# For a signed-in DSM administrator it leaves a one-time ticket in the private
# package directory; the control service exchanges it for its own session.
# DSM passwords and cookies never reach the service.
umask 077

reply() {
    # DSM replaces 4xx/5xx CGI answers with its own page, so always answer 200.
    printf 'Status: 200\r\nContent-Type: application/json; charset=utf-8\r\nCache-Control: no-store\r\n\r\n%s\n' "$1"
    exit 0
}

[ "${REQUEST_METHOD:-GET}" = "POST" ] || reply '{"error":"method"}'
case "${HTTP_ORIGIN:-}" in
    "http://${HTTP_HOST:-}"|"https://${HTTP_HOST:-}") ;;
    *) reply '{"error":"origin"}' ;;
esac
# A custom header cannot be sent cross-origin without a CORS preflight.
[ -n "${HTTP_X_SYNO_TOKEN:-}" ] || reply '{"error":"token"}'

AUTH="${OFDL_AUTHENTICATE_CGI:-/usr/syno/synoman/webman/modules/authenticate.cgi}"
user="$("$AUTH" 2>/dev/null)" || reply '{"error":"auth"}'
user="${user%"$(printf '\r')"}"
case "$user" in ''|*[[:cntrl:]]*) reply '{"error":"auth"}' ;; esac

# Only administrators skip the web password. Compare the numeric group id.
admin_gid="$(awk -F: '$1=="administrators" {print $3; exit}' "${OFDL_GROUP_FILE:-/etc/group}")"
case "$admin_gid" in ''|*[!0-9]*) reply '{"error":"denied"}' ;; esac
gids="$(id -G -- "$user" 2>/dev/null)" || reply '{"error":"denied"}'
case " $gids " in *" $admin_gid "*) ;; *) reply '{"error":"denied"}' ;; esac

DIR="${SYNOPKG_PKGVAR:-/var/packages/OnlyFansDL/var}/run/tickets"
mkdir -p "$DIR" 2>/dev/null || reply '{"error":"ticket"}'
ticket="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
[ "${#ticket}" = 64 ] || reply '{"error":"ticket"}'
# Only the hash is stored; the ticket itself goes to the DSM page once.
name="$(printf '%s' "$ticket" | sha256sum | cut -d' ' -f1)"
[ "${#name}" = 64 ] || reply '{"error":"ticket"}'
printf '%s' "$user" > "$DIR/$name" 2>/dev/null || reply '{"error":"ticket"}'
reply "{\"ticket\":\"$ticket\"}"
