#!/bin/sh
set -eu

HTML_DIR="/usr/share/nginx/html"

json_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | tr -d '\r\n'
}

DOMAIN_VAL="${DOMAIN:-}"
DEFAULT_ORIGIN=""
if [ -n "$DOMAIN_VAL" ]; then
  case "$DOMAIN_VAL" in
    http://*|https://*) DEFAULT_ORIGIN="${DOMAIN_VAL%/}" ;;
    *) DEFAULT_ORIGIN="https://${DOMAIN_VAL%/}" ;;
  esac
fi

API_BASE_URL="${VITE_API_BASE_URL:-$DEFAULT_ORIGIN}"
PUBLIC_WEB_URL="${VITE_PUBLIC_WEB_URL:-$DEFAULT_ORIGIN}"
GOOGLE_CLIENT_ID_VAL="${VITE_GOOGLE_CLIENT_ID:-${GOOGLE_CLIENT_ID:-}}"

{
  printf 'window.__YUPIBOARD_ENV__ = {\n'
  printf '  VITE_API_BASE_URL: "%s",\n' "$(json_escape "$API_BASE_URL")"
  printf '  VITE_PUBLIC_WEB_URL: "%s",\n' "$(json_escape "$PUBLIC_WEB_URL")"
  printf '  VITE_GOOGLE_CLIENT_ID: "%s"\n' "$(json_escape "$GOOGLE_CLIENT_ID_VAL")"
  printf '};\n'
} > "${HTML_DIR}/runtime-config.js"

if [ -n "${ANDROID_CERT_SHA256:-}" ]; then
  mkdir -p "${HTML_DIR}/.well-known"
  FINGERPRINTS=""
  OLD_IFS="$IFS"
  IFS=','
  for raw_fp in $ANDROID_CERT_SHA256; do
    fp="$(printf '%s' "$raw_fp" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
    if [ -n "$fp" ]; then
      escaped_fp="$(json_escape "$fp")"
      if [ -n "$FINGERPRINTS" ]; then
        FINGERPRINTS="${FINGERPRINTS},\"${escaped_fp}\""
      else
        FINGERPRINTS="\"${escaped_fp}\""
      fi
    fi
  done
  IFS="$OLD_IFS"

  if [ -n "$FINGERPRINTS" ]; then
    printf '[{"relation":["delegate_permission/common.handle_all_urls"],"target":{"namespace":"android_app","package_name":"com.yupiboard.app","sha256_cert_fingerprints":[%s]}}]\n' "$FINGERPRINTS" \
      > "${HTML_DIR}/.well-known/assetlinks.json"
  fi
fi
