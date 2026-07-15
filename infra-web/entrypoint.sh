#!/bin/bash

if [ -n "$FLAV_API_URL" ]; then
    flav init "$FLAV_API_URL"
fi

echo "export TMOUT=900" >> /home/flavuser/.bashrc
echo "readonly TMOUT" >> /home/flavuser/.bashrc

echo "python /home/flavuser/src/cli/repl.py" >> /home/flavuser/.bashrc

echo "exit" >> /home/flavuser/.bashrc

exec timeout 3600 ttyd -W -O -c "${TTYD_TOKEN}:${TTYD_TOKEN}" -p 7681 bash  