"""Запуск прежнего расчётного ядра на демонстрационном графе из проекта."""

import json
from pathlib import Path
from udt_calc import Model, analyze

def main():
    # Исходные параметры берём из существующего синтетического примера.
    path = Path(__file__).resolve().parents[3] / "examples" / "demo_graph.json"
    model = Model.model_validate_json(path.read_text(encoding="utf-8"))
    result = analyze(model)
    print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()