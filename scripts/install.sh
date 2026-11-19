#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

find_python() {
    for candidate in python3 python3.12 python3.11; do
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
            command -v "$candidate"
            return 0
        fi
    done
    return 1
}

if PYTHON=$(find_python); then
    exec "$PYTHON" "$SCRIPT_DIR/install_autostart.py" "$@"
fi

echo "Installation de Python 3.11 ou supérieur…"
case "$(uname -s)" in
    Linux)
        if command -v apt-get >/dev/null 2>&1; then
            sudo -A apt-get update
            sudo -A apt-get install --yes python3 python3-venv
            if ! find_python >/dev/null; then
                if sudo -A apt-get install --yes python3.12 python3.12-venv; then
                    :
                elif sudo -A apt-get install --yes python3.11 python3.11-venv; then
                    :
                else
                    echo "Aucun paquet Python 3.11+ disponible dans les dépôts configurés." >&2
                    exit 1
                fi
            fi
        elif command -v dnf >/dev/null 2>&1; then
            sudo -A dnf install --assumeyes python3
            if ! find_python >/dev/null; then
                sudo -A dnf install --assumeyes python3.11
            fi
        elif command -v pacman >/dev/null 2>&1; then
            sudo -A pacman --sync --noconfirm python
        else
            echo "Gestionnaire de paquets non pris en charge ; installez Python 3.11+." >&2
            exit 1
        fi
        ;;
    Darwin)
        if ! command -v brew >/dev/null 2>&1; then
            echo "Homebrew est nécessaire pour installer Python : https://brew.sh" >&2
            exit 1
        fi
        brew install python@3.12
        PYTHON="$(brew --prefix python@3.12)/bin/python3.12"
        if [ -x "$PYTHON" ]; then
            exec "$PYTHON" "$SCRIPT_DIR/install_autostart.py" "$@"
        fi
        ;;
    *)
        echo "Système non pris en charge." >&2
        exit 1
        ;;
esac

if PYTHON=$(find_python); then
    exec "$PYTHON" "$SCRIPT_DIR/install_autostart.py" "$@"
fi
echo "Python 3.11+ reste introuvable après installation ; vérifiez les paquets disponibles sur votre système." >&2
exit 1
