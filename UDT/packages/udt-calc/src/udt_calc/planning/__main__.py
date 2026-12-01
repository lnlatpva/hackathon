"""Запуск расширенного ядра из терминала без API и базы данных."""

import argparse
import json
from pathlib import Path
from . import PlanRequest, CompareRequest, analyze_plan, compare_plans

def main():
    parser = argparse.ArgumentParser(description='Расчёт производственного плана UDT')
    parser.add_argument('file', type=Path, help='JSON с моделью или сценарием')
    parser.add_argument('--compare', action='store_true', help='Сравнить базовый и новый сценарии')
    parser.add_argument('--output', type=Path, help='Сохранить результат в JSON')
    args = parser.parse_args()
    data = args.file.read_text(encoding='utf-8')
    result = (compare_plans(CompareRequest.model_validate_json(data)) if args.compare
              else analyze_plan(PlanRequest.model_validate_json(data)))
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(output + '\n', encoding='utf-8')
    else:
        print(output)

if __name__ == '__main__':
    main()