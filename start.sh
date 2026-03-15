#!/bin/bash
# Starts utility meter monitoring in a tmux session with two panes:
#   Left:  rtl_tcp (RTL-SDR server)
#   Right: rtlamr → ingest.py (decoder + InfluxDB writer)

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Load .env
set -a
source "$SCRIPT_DIR/.env"
set +a

# Set up Python venv
VENV_DIR="$SCRIPT_DIR/.venv"
if [ ! -d "$VENV_DIR" ]; then
  echo "Creating Python venv..."
  python3 -m venv "$VENV_DIR"
  "$VENV_DIR/bin/pip" install -q influxdb-client
fi

SESSION="watermeter"

# Kill existing session if present
tmux kill-session -t "$SESSION" 2>/dev/null || true

# Create session with rtl_tcp in the first pane
tmux new-session -d -s "$SESSION" -n monitor \
  "rtl_tcp -p ${RTL_TCP_PORT:-1235}; read -p 'rtl_tcp exited. Press Enter to close.'"

# Give rtl_tcp a moment to start
sleep 2

# Split and run rtlamr → ingest.py in the second pane
tmux split-window -h -t "$SESSION:monitor" \
  "export INFLUX_URL='$INFLUX_URL' INFLUX_TOKEN='$INFLUX_TOKEN' INFLUX_ORG='$INFLUX_ORG' INFLUX_BUCKET='$INFLUX_BUCKET'; \
   rtlamr -server=127.0.0.1:${RTL_TCP_PORT:-1235} \
     -msgtype=scm,scm+ \
     -format=json 2>/dev/null | \
   '$SCRIPT_DIR/.venv/bin/python3' '$SCRIPT_DIR/ingest.py'; \
   read -p 'rtlamr exited. Press Enter to close.'"

# Attach to the session
tmux attach -t "$SESSION"