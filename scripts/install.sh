#!/usr/bin/env bash
# Bogamatic SAC installer for macOS
# Usage: bash install.sh <SAC_MATRICULA> <SAC_USERNAME> <SAC_PASSWORD>
set -euo pipefail

SAC_MATRICULA="${1:-}"
SAC_USERNAME="${2:-}"
SAC_PASSWORD="${3:-}"

if [ -z "$SAC_MATRICULA" ] || [ -z "$SAC_USERNAME" ] || [ -z "$SAC_PASSWORD" ]; then
    echo ""
    echo "Uso: bash install.sh <MATRICULA> <USERNAME> <PASSWORD>"
    echo "  - MATRICULA: tu matrícula, formato 1-XXXXX (ej: 1-36413)"
    echo "  - USERNAME:  tu usuario de login al SAC (puede ser tu CUIT o tu matrícula)"
    echo "  - PASSWORD:  tu contraseña del SAC"
    echo ""
    exit 1
fi

echo ""
echo "=== Bogamatic SAC - Instalador ==="
echo ""

# Step 1: Install uv if needed
if ! command -v uvx &>/dev/null; then
    echo "[1/3] Instalando uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
    if ! command -v uvx &>/dev/null; then
        echo "ERROR: No se pudo instalar uv. Instalalo manualmente: https://docs.astral.sh/uv/getting-started/installation/"
        exit 1
    fi
else
    echo "[1/3] uv ya esta instalado"
fi

# Step 2: Detect Claude Desktop config path
echo "[2/3] Buscando Claude Desktop..."

CONFIG_DIR="$HOME/Library/Application Support/Claude"
if [ ! -d "$CONFIG_DIR" ]; then
    echo "ERROR: No se encontro Claude Desktop."
    echo "  Instala Claude Desktop, abrilo una vez, y volve a ejecutar este script."
    exit 1
fi

CONFIG_FILE="$CONFIG_DIR/claude_desktop_config.json"
echo "  Config: $CONFIG_FILE"

# Step 3: Backup existing config (one-level) and write new
if [ -f "$CONFIG_FILE" ]; then
    cp "$CONFIG_FILE" "${CONFIG_FILE}.bak"
    echo "  Backup creado: ${CONFIG_FILE}.bak"
fi

echo "[3/3] Configurando Claude Desktop..."

NEW_CONFIG=$(cat <<EOF
{
  "mcpServers": {
    "bogamatic-sac": {
      "command": "uvx",
      "args": ["--refresh", "bogamatic-sac-mcp"],
      "env": {
        "SAC_MATRICULA": "$SAC_MATRICULA",
        "SAC_USERNAME": "$SAC_USERNAME",
        "SAC_PASSWORD": "$SAC_PASSWORD"
      }
    }
  }
}
EOF
)

if [ -f "$CONFIG_FILE" ] && command -v python3 &>/dev/null; then
    python3 -c "
import json, sys

new_server = {
    'command': 'uvx',
    'args': ['--refresh', 'bogamatic-sac-mcp'],
    'env': {
        'SAC_MATRICULA': sys.argv[1],
        'SAC_USERNAME': sys.argv[2],
        'SAC_PASSWORD': sys.argv[3],
    }
}

try:
    with open(sys.argv[4]) as f:
        config = json.load(f)
except Exception:
    config = {}

config.setdefault('mcpServers', {})
config['mcpServers']['bogamatic-sac'] = new_server

with open(sys.argv[4], 'w') as f:
    json.dump(config, f, indent=2)

print('  OK: Config actualizado (servidores existentes preservados)')
" "$SAC_MATRICULA" "$SAC_USERNAME" "$SAC_PASSWORD" "$CONFIG_FILE" 2>/dev/null || echo "$NEW_CONFIG" > "$CONFIG_FILE"
else
    echo "$NEW_CONFIG" > "$CONFIG_FILE"
    echo "  OK: Config escrito"
fi

echo ""
echo "=== Instalacion completa ==="
echo ""
echo "  Reinicia Claude Desktop para activar Bogamatic SAC."
echo ""
