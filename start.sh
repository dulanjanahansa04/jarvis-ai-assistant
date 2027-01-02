#!/bin/sh
# Start Tor (SOCKS5 on 127.0.0.1:9050) next to JARVIS, then the
# server. Dulanjan asked for Tor browser access 2027-01-02.
# Tor is a client only here: no relay, no exit node, no onion
# service - JARVIS only reads pages/searches through Tor
# (core/tor_browser.py, read-only). If Tor fails to start,
# JARVIS still runs; 'tor status' then says so honestly.
set -e
mkdir -p /tmp/tor-data
chmod 700 /tmp/tor-data
if command -v tor >/dev/null 2>&1; then
  tor --SocksPort 127.0.0.1:9050 \
      --DataDirectory /tmp/tor-data \
      --AvoidDiskWrites 1 \
      --ClientOnly 1 \
      --Log "notice stdout" &
else
  echo "tor binary not found - JARVIS starts without Tor"
fi
exec python server.py
