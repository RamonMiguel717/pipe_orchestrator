"""Pisos de cobertura da DoD D3, lidos do coverage.xml gerado pelo pytest-cov.

80 % em ir, sdk, runner e server/engine; 60 % no restante do pacote. Sai com 1 se algum piso falhar.
Uso: python scripts/coverage_floors.py [coverage.xml]
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

STRICT = {"pipeorc/ir": 0.80, "pipeorc/sdk": 0.80, "pipeorc/runner": 0.80, "pipeorc/server/engine": 0.80}
DEFAULT_FLOOR = 0.60


def main(argv: list[str]) -> int:
    xml_path = Path(argv[0] if argv else "coverage.xml")
    if not xml_path.exists():
        print(f"coverage.xml não encontrado em {xml_path}; rode o pytest com --cov-report=xml")
        return 1
    root = ET.parse(xml_path).getroot()
    totals: dict[str, list[int]] = {k: [0, 0] for k in [*STRICT, "outros"]}
    for cls in root.iter("class"):
        filename = cls.get("filename", "").replace("\\", "/")
        if not filename.startswith("pipeorc/"):
            filename = "pipeorc/" + filename
        lines = cls.findall("./lines/line")
        hit = sum(1 for ln in lines if int(ln.get("hits", "0")) > 0)
        group = next((k for k in STRICT if filename.startswith(k + "/")), "outros")
        totals[group][0] += hit
        totals[group][1] += len(lines)

    failed = False
    print(f"{'grupo':<24} {'cobertura':>9} {'piso':>6}")
    for group, (hit, total) in totals.items():
        if total == 0:
            continue
        rate = hit / total
        floor = STRICT.get(group, DEFAULT_FLOOR)
        ok = rate >= floor
        failed |= not ok
        print(f"{group:<24} {rate:>8.1%} {floor:>6.0%} {'ok' if ok else 'ABAIXO DO PISO'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
