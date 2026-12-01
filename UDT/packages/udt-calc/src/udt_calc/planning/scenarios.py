"""Изменяем отдельную копию модели и сравниваем результаты. База остаётся неизменной."""

import hashlib
import json
from .contracts import PlanModel, PlanRequest
from .solver import analyze_plan
from .validation import validate

def model_hash(model):
    # Сортируем ключи, чтобы порядок полей JSON не влиял на контрольную сумму.
    raw = json.dumps(model.model_dump(mode='json'), sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()

def apply_changes(model, changes):
    raw = model.model_dump(mode='json')
    # Менять можно только бизнес-параметры, перечисленные здесь, а не произвольный код.
    allowed_model = {'name', 'period_seconds', 'fixed_cost', 'precedence', 'target_operation_id',
                     'precedence_complete', 'assume_independent_resources', 'wip_location_ids'}
    for change in changes:
        if change.entity == 'model':
            if change.action != 'update' or change.entity_id != model.id or not set(change.values) <= allowed_model:
                raise ValueError('Недопустимое изменение параметров модели')
            raw.update(change.values)
            continue
        records = raw[change.entity]
        found = [i for i, record in enumerate(records) if record['id'] == change.entity_id]
        if change.action == 'add':
            if found or 'id' in change.values and change.values['id'] != change.entity_id:
                raise ValueError(f'Конфликт идентификатора {change.entity_id}')
            records.append({**change.values, 'id': change.entity_id,
                            'source': f'Сценарий: {change.reason}'})
        elif len(found) != 1:
            raise ValueError(f'Объект не найден: {change.entity}/{change.entity_id}')
        elif change.action == 'remove':
            if change.values:
                raise ValueError('При удалении не нужно передавать values')
            records.pop(found[0])
        else:
            if {'id', 'source'} & set(change.values):
                raise ValueError('Идентификатор и источник нельзя заменять напрямую')
            records[found[0]].update(change.values)
            records[found[0]]['source'] = f'Сценарий: {change.reason}'
    raw['source_kind'] = 'synthetic'
    raw['source'] = 'Сценарий на основе: ' + model.id
    # Проверяем весь изменённый граф после применения всех изменений, а не по одному полю.
    changed = PlanModel.model_validate(raw)
    validate(changed)
    return changed

def compare_plans(request):
    original = request.base.model
    before_hash = model_hash(original)
    changed = apply_changes(original, request.changes)
    # Настройки решателя одинаковые, поэтому сравнение воспроизводимо.
    projected_request = PlanRequest(model=changed, objective=request.base.objective,
                                    integer_batches=request.base.integer_batches)
    baseline = analyze_plan(request.base)
    projected = analyze_plan(projected_request)
    if model_hash(original) != before_hash:
        raise RuntimeError('Исходная модель была изменена')
    deltas = {}
    if baseline['status'] == projected['status'] == 'estimated':
        if original.currency == changed.currency:
            for field in ('revenue', 'total_cost', 'profit', 'unit_cost'):
                a, b = baseline['economics'][field], projected['economics'][field]
                deltas[field] = round(b - a, 6) if a is not None and b is not None else None
        old_orders = {o['id']: o for o in baseline['orders']}
        deltas['orders'] = {o['id']: round(o['accepted_expected'] - old_orders[o['id']]['accepted_expected'], 6)
                            for o in projected['orders'] if o['id'] in old_orders
                            and o['item_id'] == old_orders[o['id']]['item_id'] and o['unit'] == old_orders[o['id']]['unit']}
        if original.period_seconds != changed.period_seconds:
            # Абсолютные значения за разные периоды отображаются отдельно, а не как сопоставимые KPI.
            deltas = None
        elif original.target_operation_id == changed.target_operation_id:
            a, b = baseline['lead_time']['value'], projected['lead_time']['value']
            deltas['lead_seconds'] = round(b - a, 6) if a is not None and b is not None else None
    return {'baseline_hash': before_hash, 'projected_hash': model_hash(changed),
            'baseline': baseline, 'projected': projected, 'deltas': deltas,
            'comparable_period': original.period_seconds == changed.period_seconds,
            'changes': [c.model_dump(mode='json') for c in request.changes]}