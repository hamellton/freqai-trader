#!/usr/bin/env bash
# Open the Windows host's panels on this Mac through an SSH tunnel (Ctrl+C to close):
#   FreqUI ML bot       http://127.0.0.1:18080   (add the other bots in FreqUI: http://127.0.0.1:18081 baseline, http://127.0.0.1:18083 futures)
#   control service     http://127.0.0.1:18090/api/bots
# Logins are in .env.windows (FT_API_USERNAME / FT_API_PASSWORD, CONTROL_USERNAME / CONTROL_PASSWORD).
source "$(dirname "$0")/_lib.sh"
HOST="${WIN_HOST:-orbit-win}"
echo "Tunnel to $HOST: FreqUI http://127.0.0.1:18080 , control http://127.0.0.1:18090 (Ctrl+C to close)"
exec ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
  -L 18080:127.0.0.1:8080 -L 18081:127.0.0.1:8081 -L 18083:127.0.0.1:8083 -L 18090:127.0.0.1:8090 "$HOST"
