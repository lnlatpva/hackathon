"""Приёмочные проверки нового планирования: материалы, труд, логистика и экономика."""

import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from udt_calc.planning import PlanRequest, CompareRequest, Change, analyze_plan, compare_plans, apply_changes, model_hash

EXAMPLES = Path(__file__).resolve().parents[3] / 'examples'
SOURCE = 'Синтетический тест, не измерение'

def entity(id, **fields):
    return {'id': id, 'name': id, 'source': SOURCE, **fields}

def flow(id, quantity):
    return {'item_id': id, 'quantity': quantity}

def model_data():
    # Независимый от фабрики минимальный пример: заготовку превращаем в продукт.
    return entity('line', source_kind='synthetic', period_seconds=100, inventory_complete=True,
                  fixed_cost=10, items=[entity('raw', unit='шт.', consumption_cost=3, inventory_value=3),
                                        entity('finished', unit='шт.', consumption_cost=0, inventory_value=3)],
                  locations=[entity('shop'), entity('client')],
                  stocks=[entity('s', location_id='shop', item_id='raw', initial=20, supply=0)],
                  resources=[entity('worker', kind='labor', quantity=1, cost_per_unit_per_period=20)],
                  operations=[entity('op', location_id='shop', cycle_seconds=10,
                                     inputs=[flow('raw', 1)], outputs=[flow('finished', 1)],
                                     channels=1, cost_per_cycle=1, work=[{'resource_id':'worker','seconds':10}])],
                  routes=[entity('truck', from_location_id='shop', to_location_id='client',
                                 loads=[flow('finished', 1)], batch_size=2, full_batch=True,
                                 trip_seconds=5, cost_per_trip=2)],
                  orders=[entity('order', item_id='finished', location_id='client', demand=20, price=10)])

def run(model=None, objective='max_output', integer=True):
    return analyze_plan(PlanRequest(model=model or model_data(), objective=objective, integer_batches=integer))

def sold(result):
    return result['orders'][0]['accepted_expected']

def test_operation_and_resource_capacity():
    result = run()
    assert sold(result) == 10
    assert result['operations'][0]['cycles'] == 10
    assert result['resources'][0]['used_seconds'] == 100
    assert result['economics']['revenue'] == 100
    assert result['economics']['total_cost'] == 80
    assert result['economics']['profit'] == 20

def test_material_limit_and_fixed_batch():
    model = model_data()
    model['stocks'][0]['initial'] = 7
    result = run(model)
    assert sold(result) == 6
    assert result['logistics'][0]['trips'] == 3
    assert result['inventory_value']['delta'] == -18

def test_partial_batch():
    model = model_data()
    model['stocks'][0]['initial'] = 7
    model['routes'][0]['full_batch'] = False
    result = run(model)
    assert sold(result) == 7
    assert result['logistics'][0]['trips'] == 4

def test_material_reserve():
    model = model_data()
    model['stocks'][0].update(initial=10, reserve=4)
    assert sold(run(model)) == 6

def test_zero_stock_is_not_missing():
    model = model_data()
    model['stocks'][0]['initial'] = 0
    assert sold(run(model)) == 0

def test_incomplete_stock_is_not_zero():
    model = model_data()
    model['inventory_complete'] = False
    with pytest.raises(ValueError, match='полнота'):
        run(model)

def test_shared_worker_and_logistics():
    model = model_data()
    model['routes'][0]['resource_ids'] = ['worker']
    # На две единицы нужно 20 секунд обработки и 5 секунд доставки.
    assert sold(run(model)) == 8

def test_adding_worker_does_not_duplicate_station():
    model = model_data()
    model['resources'][0]['quantity'] = 2
    assert sold(run(model)) == 10
    model['operations'][0]['channels'] = 2
    assert sold(run(model)) == 20

def test_no_worker_no_output():
    model = model_data()
    model['resources'][0]['quantity'] = 0
    assert sold(run(model)) == 0

def test_stock_location_requires_route():
    model = model_data()
    model['routes'] = []
    assert sold(run(model)) == 0

def test_quality_is_expected_good_output():
    model = model_data()
    model['operations'][0]['yield_rate'] = 0.8
    result = run(model)
    assert sold(result) == 8
    assert result['operations'][0]['expected_rejects']['finished'] == 2
    assert result['operations'][0]['cycles'] == 10

def test_zero_sale_profit_still_has_fixed_costs():
    model = model_data()
    model['orders'][0]['price'] = 1
    result = run(model, 'max_profit')
    assert sold(result) == 0
    assert result['economics']['profit'] == -30
    assert result['economics']['unit_cost'] is None

def test_missing_cost_does_not_prevent_physical_plan():
    model = model_data()
    model['items'][0]['consumption_cost'] = None
    result = run(model)
    assert sold(result) == 10
    assert result['economics']['status'] == 'unavailable'
    with pytest.raises(ValueError, match='прибыль'):
        run(model, 'max_profit')

def test_model_can_be_infeasible():
    model = model_data()
    model['stocks'][0].update(initial=0, reserve=1)
    assert run(model)['status'] == 'infeasible'

def test_invalid_reference_and_negative_count():
    model = model_data()
    model['operations'][0]['work'][0]['resource_id'] = 'missing'
    with pytest.raises(ValueError, match='Неизвестный'):
        run(model)
    model['resources'][0]['quantity'] = -1
    with pytest.raises(ValidationError):
        run(model)

def test_material_cycles_rejected():
    model = model_data()
    model['operations'][0]['outputs'] = [flow('raw', 2)]
    with pytest.raises(ValueError, match='цикл'):
        run(model)

def test_route_distance_and_trip_duration():
    model = model_data()
    route = model['routes'][0]
    route.update(trip_seconds=None,distance_m=8,speed_mps=2,handling_seconds=2,return_distance_m=8,return_speed_mps=2)
    result = run(model)
    assert result['logistics'][0]['trip_seconds'] == 10
    assert result['logistics'][0]['distance_m'] == 80

def test_continuous_relaxation():
    model = model_data()
    model['stocks'][0]['initial'] = 7
    result = run(model, integer=False)
    assert sold(result) == 7
    assert result['logistics'][0]['trips'] == 3.5

def test_scenario_preserves_base_and_compares():
    base = PlanRequest(model=model_data())
    old_hash = model_hash(base.model)
    changes = [Change(action='update', entity='stocks', entity_id='s', values={'initial':4}, reason='Уменьшение поставки')]
    result = compare_plans(CompareRequest(base=base, changes=changes))
    assert sold(result['baseline']) == 10
    assert sold(result['projected']) == 4
    assert result['deltas']['orders']['order'] == -6
    assert model_hash(base.model) == old_hash
    assert result['projected_hash'] != old_hash

def test_structural_change_and_reference_validation():
    base = PlanRequest(model=model_data()).model
    with pytest.raises(ValueError):
        apply_changes(base, [Change(action='remove', entity='resources', entity_id='worker', reason='Проверка')])
    changes = [Change(action='add', entity='resources', entity_id='second', values={'name':'Второй', 'kind':'labor', 'quantity':1}, reason='Новый работник')]
    changed = apply_changes(base, changes)
    assert len(changed.resources) == 2
    assert len(base.resources) == 1

def test_period_change_not_compared_as_equal():
    base = PlanRequest(model=model_data())
    result = compare_plans(CompareRequest(base=base, changes=[Change(action='update',entity='model',entity_id='line',values={'period_seconds':200},reason='Другая смена')]))
    assert result['comparable_period'] is False
    assert result['deltas'] is None

def test_lead_time_unknown_when_precedence_missing():
    result = run()
    assert result['lead_time']['value'] is None
    model = model_data()
    model.update(target_operation_id='op', precedence_complete=True)
    assert run(model)['lead_time']['value'] == 10

def test_factory_demo_and_scenario():
    request = CompareRequest.model_validate_json((EXAMPLES/'factory_planning_scenario.json').read_text(encoding='utf-8'))
    result = compare_plans(request)
    assert sold(result['baseline']) == 6
    assert sold(result['projected']) == 10
    assert result['deltas']['profit'] == 206000
    documentary = json.loads((EXAMPLES/'factory_documentary_extended.json').read_text(encoding='utf-8'))
    assert len(documentary['item_catalog']) == 38
    assert documentary['operations'][7]['normalized_cycle_seconds'] is None
    assert documentary['financial_example']['profit_arithmetic'] == -433000

def test_unrelated_workshop_multiple_products():
    request = PlanRequest.model_validate_json((EXAMPLES/'workshop_planning_demo.json').read_text(encoding='utf-8'))
    result = analyze_plan(request)
    assert result['economics']['profit'] == 800
    assert result['economics']['unit_cost'] is None

def test_cost_rule_links_distance_to_cost():
    model = model_data()
    model['routes'][0].update(distance_m=8, return_distance_m=8)
    model['cost_rules'] = [entity('fuel', basis='distance_m', target_id='truck', rate=2)]
    result = run(model)
    assert result['economics']['total_cost'] == 240

def test_wip_scope_and_exclusion():
    model = model_data()
    model['wip_location_ids'] = ['shop']
    result = run(model)
    assert result['wip_value']['initial'] == 60
    assert result['wip_value']['end'] == 30
    model['items'][0]['include_in_wip'] = False
    assert run(model)['wip_value']['initial'] == 0

def test_cost_per_accepted_unit_affects_profit_optimization():
    model = model_data()
    model['cost_rules'] = [entity('fee', basis='accepted_unit', target_id='order', rate=10)]
    assert sold(run(model, 'max_profit')) == 0