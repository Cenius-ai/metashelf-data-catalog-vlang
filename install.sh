#!/usr/bin/env bash
# Metashelf Data Catalog — dependency install + schema + demo seed.
# Runs as an unprivileged user, installs only project dependencies with pip,
# and EXITS. Starting the server is a separate command: bash run.sh
set -euo pipefail
cd "$(dirname "$0")"

pip_install() {
  python3 -m pip install "$@" || python3 -m pip install --user "$@"
}

echo "==> Installing Python dependencies"
pip_install --upgrade pip setuptools wheel
pip_install -r requirements.txt

# Session signing key: generated once, never a hardcoded production secret.
if [ ! -f .env ]; then
  SECRET_VALUE="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
  {
    echo "SECRET_KEY=${SECRET_VALUE}"
    echo "METASHELF_DB=metashelf.db"
    echo "HOST=0.0.0.0"
    echo "PORT=8000"
  } > .env
  echo "==> Wrote .env with a freshly generated SECRET_KEY"
else
  echo "==> Keeping the existing .env"
fi

echo "==> Creating and seeding the SQLite database"
python3 -m app.seed

echo "==> Import self-check"
python3 -c "import app.main; print('app imports cleanly')"

echo
echo "Setup complete. Start the app with:  bash run.sh"
echo "Then open http://localhost:8000/catalog — demo accounts are listed in README.md (## Demo accounts)"
