#!/usr/bin/env python3
"""Den erfundenen Beispiel-Bildsatz neu schreiben (ki_sehen/beispiel).

Nur nötig, wenn sich das Format ändert. Die Bilder sind farbige Rechtecke,
keine Fotos.
"""
from __future__ import annotations

import sys
from pathlib import Path

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from sehen.beispielbilder import beispiel_bauen  # noqa: E402
from sehen.bildsatz import BEISPIEL_ORDNER, speichern  # noqa: E402


def main() -> int:
    ziel = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else BEISPIEL_ORDNER
    bildsatz = beispiel_bauen(ziel)
    speichern(bildsatz)
    print(f'{len(bildsatz.bilder)} erfundene Bilder in {ziel}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
