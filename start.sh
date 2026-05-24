#!/bin/bash
# bite binary // session vault
echo ""
echo "  Starting bite binary Session Vault..."
echo ""
cd "$(dirname "$0")"
python3 server.py
