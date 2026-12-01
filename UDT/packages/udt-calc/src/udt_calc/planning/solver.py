"""Единый материально-ресурсный расчёт (LP/MILP).

Переменные — количество циклов, рейсов, перемещённых комплектов, продаж и остатков.
Ограничения — обычные линейные равенства/неравенства. SciPy решает их совместно.
Мы не моделируем события во времени и не выдаём план за гарантированный выпуск смены.
"""

from collections import defaultdict
from math import inf
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix
from .validation import validate
from .lead_time import lead_time

class LinearPlan:
    """Небольшой помощник: переводим понятные бизнес-ограничения в матрицу решателя."""

    def __init__(self):
        self.names, self.lower, self.upper, self.integer = [], [], [], []
        self.rows = []

    def variable(self, name, upper=inf, lower=0, integer=False):
        index = len(self.names)
        self.names.append(name)
        self.lower.append(lower)
        self.upper.append(upper)
        self.integer.append(int(integer))
        return index

    def constraint(self, name, coefficients, lower=-inf, upper=inf):
        self.rows.append((name, dict(coefficients), lower, upper))

    def vector(self, coefficients):
        vector = np.zeros(len(self.names))
        for index, value in coefficients.items():
            vector[index] = value
        return vector

    def solve(self, objective):
        # Используем разреженную матрицу: большинство переменных не связаны напрямую.
        rr, cc, vv, low, high = [], [], [], [], []
        for i, (_, coefficients, lower, upper) in enumerate(self.rows):
            low.append(lower)
            high.append(upper)
            for j, value in coefficients.items():
                if value:
                    rr.append(i)
                    cc.append(j)
                    vv.append(value)
        matrix = coo_matrix((vv, (rr, cc)), shape=(len(self.rows), len(self.names))).tocsc()
        return milp(self.vector(objective), integrality=np.array(self.integer),
                    bounds=Bounds(self.lower, self.upper),
                    constraints=LinearConstraint(matrix, low, high),
                    options={'time_limit': 8, 'mip_rel_gap': 0.0})


def rounded(value):
    # Не превращаем погрешность решателя 0.0000000001 в лишнюю деталь или рубль.
    return round(float(value), 6)

def analyze_plan(request):
    model = request.model
    graph = validate(model)
    problem = LinearPlan()
    items = {i.id: i for i in model.items}
    resources = {r.id: r for r in model.resources}
    stocks = {(s.location_id, s.item_id): s for s in model.stocks}
    balances = defaultdict(lambda: defaultdict(float))
    resource_load = defaultdict(lambda: defaultdict(float))
    variable_cost = defaultdict(float)
    missing_costs = []
    activity = {}  # Используется для устранения бессмысленного выпуска и лишних рейсов.
    op_vars, trip_vars, transfer_vars, sale_vars, end_vars = {}, {}, {}, {}, {}
    operation_limits, route_limits = {}, {}

    def cost(index, rate, label, factor=1):
        if rate is None:
            missing_costs.append(label)
        else:
            variable_cost[index] += rate * factor

    # 1. Операции: потребление входов и ожидаемый годный выход за каждый цикл.
    for op in model.operations:
        available = (model.period_seconds - op.downtime_seconds) * op.channels
        operation_limits[op.id] = available / op.duration
        x = problem.variable(f'operation:{op.id}', upper=operation_limits[op.id], integer=request.integer_batches)
        op_vars[op.id] = x
        activity[x] = 1
        cost(x, op.cost_per_cycle, f'операция {op.id}')
        for flow in op.inputs:
            balances[op.location_id, flow.item_id][x] -= flow.quantity
            cost(x, items[flow.item_id].consumption_cost, f'материал {flow.item_id}', flow.quantity)
        for flow in op.outputs:
            balances[op.location_id, flow.item_id][x] += flow.quantity * op.yield_rate
        for work in op.work:
            resource_load[work.resource_id][x] += work.seconds

    # 2. Перевозки: число рейсов и количество перевезённых комплектов — разные переменные.
    # Фиксированная партия: q = batch_size * trips; неполная разрешена: q <= ... .
    for route in model.routes:
        route_limits[route.id] = model.period_seconds * route.channels / route.duration
        n = problem.variable(f'trips:{route.id}', upper=route_limits[route.id], integer=request.integer_batches)
        q = problem.variable(f'transfer:{route.id}', upper=route_limits[route.id] * route.batch_size,
                             integer=request.integer_batches)
        trip_vars[route.id], transfer_vars[route.id] = n, q
        activity[n], activity[q] = 1, 1
        problem.constraint(f'batch:{route.id}', {q: 1, n: -route.batch_size},
                           lower=0 if route.full_batch else -inf, upper=0)
        for flow in route.loads:
            balances[route.from_location_id, flow.item_id][q] -= flow.quantity
            balances[route.to_location_id, flow.item_id][q] += flow.quantity
        for rid in route.resource_ids:
            resource_load[rid][n] += route.duration
        cost(n, route.cost_per_trip, f'маршрут {route.id}')

    # 3. Спрос ограничивает продажи, а не физическую мощность производства.
    # Продажи непрерывны: при yield_rate < 1 расчёт отражает ожидаемое количество годных.
    for order in model.orders:
        sold = problem.variable(f'sale:{order.id}', upper=order.demand)
        sale_vars[order.id] = sold
        balances[order.location_id, order.item_id][sold] -= 1
        if order.price is None:
            missing_costs.append(f'цена заказа {order.id}')

    # 4. Материальный баланс для каждой пары «место — материал».
    # Начальный запас + поставки + производство + ввоз = расход + вывоз + продажи + остаток.
    # Запасы не подменяют друг друга между локациями: требуется явная перевозка.
    for location, item in sorted(set(balances) | set(stocks)):
        stock = stocks.get((location, item))
        end = problem.variable(f'end:{location}:{item}',
                               lower=stock.reserve if stock else 0,
                               upper=stock.end_capacity if stock and stock.end_capacity is not None else inf)
        end_vars[location, item] = end
        available = stock.initial + stock.supply if stock else 0
        row = dict(balances[location, item])
        row[end] = -1
        problem.constraint(f'material:{location}:{item}', row, lower=-available, upper=-available)

    # 5. Общие ресурсы: все назначенные операции и перевозки используют один фонд времени.
    resource_limits = {}
    for resource in model.resources:
        limit = resource.quantity * (model.period_seconds - resource.downtime_seconds_per_unit)
        resource_limits[resource.id] = limit
        problem.constraint(f'resource:{resource.id}', resource_load[resource.id], upper=limit)
    fixed_cost = model.fixed_cost
    if fixed_cost is None:
        missing_costs.append('постоянные расходы')
    else:
        for resource in model.resources:
            if resource.cost_per_unit_per_period is not None:
                fixed_cost += resource.quantity * resource.cost_per_unit_per_period
    for resource in model.resources:
        if resource.cost_per_unit_per_period is None and resource.quantity:
            missing_costs.append(f'тариф ресурса {resource.id}')
    # Дополнительные тарифы связываем с реальными переменными решателя.
    # Например, стоимость километража меняется при изменении длины маршрута.
    route_by_id = {r.id: r for r in model.routes}
    for rule in model.cost_rules:
        if rule.basis == 'external_quantity':
            if fixed_cost is not None:
                fixed_cost += rule.rate * rule.quantity
        elif rule.basis == 'resource_hour':
            for index, seconds in resource_load[rule.target_id].items():
                variable_cost[index] += rule.rate * seconds / 3600
        elif rule.basis == 'distance_m':
            route = route_by_id[rule.target_id]
            variable_cost[trip_vars[route.id]] += rule.rate * (route.distance_m + route.return_distance_m)
        elif rule.basis == 'accepted_unit':
            variable_cost[sale_vars[rule.target_id]] += rule.rate
    missing_costs = sorted(set(missing_costs))
    if request.objective == 'max_profit' and missing_costs:
        raise ValueError('Нельзя максимизировать прибыль: не заданы ' + ', '.join(missing_costs))

    # 6. Целевая функция: выпуск по спросу либо прибыль. SciPy минимизирует, поэтому знак минус.
    if request.objective == 'max_profit':
        objective = dict(variable_cost)
        for order in model.orders:
            objective[sale_vars[order.id]] = objective.get(sale_vars[order.id], 0) - order.price
    else:
        objective = {sale_vars[o.id]: -o.priority for o in model.orders}
    if len(problem.names) > 4000:
        raise ValueError('Слишком много переменных для интерактивного расчёта')
    result = problem.solve(objective)
    if result.status == 2:
        return {'status': 'infeasible', 'reason': 'Нет допустимого плана. Проверьте обязательные остатки, доступность материалов и ресурсов.'}
    if result.status != 0:
        return {'status': 'unavailable', 'reason': 'Не удалось доказать оптимальность в пределах времени расчёта', 'solver_status': int(result.status)}

    # 7. При одинаковом выпуске выбираем наименее затратный план, затем минимальную активность.
    # Фиксируем достигнутую цель, чтобы следующий расчёт не ухудшил её.
    tolerance = 1e-7
    problem.constraint('best_objective', objective, upper=float(result.fun) + tolerance)
    if request.objective == 'max_output' and not missing_costs:
        second = problem.solve(variable_cost)
        if second.status != 0:
            return {'status': 'unavailable', 'reason': 'Не завершён дополнительный расчёт минимальных затрат'}
        result = second
        problem.constraint('best_cost', variable_cost, upper=float(result.fun) + tolerance)
    final = problem.solve(activity)
    if final.status != 0:
        return {'status': 'unavailable', 'reason': 'Не завершён расчёт минимальной активности'}
    values = final.x
    def value(index):
        return rounded(max(0, values[index]))

    # 8. Превращаем решение обратно в понятные показатели, не раскрывая матрицу пользователю.
    operations = []
    for op in model.operations:
        count = value(op_vars[op.id])
        available = operation_limits[op.id]
        operations.append({'id': op.id, 'name': op.name, 'cycles': count, 'cycle_limit': rounded(available),
                           'cycle_seconds': op.duration, 'utilization_percent': rounded(count / available * 100) if available else None,
                           'expected_outputs': {f.item_id: rounded(count * f.quantity * op.yield_rate) for f in op.outputs},
                           'expected_rejects': {f.item_id: rounded(count * f.quantity * (1 - op.yield_rate)) for f in op.outputs}})
    resource_report = []
    for resource in model.resources:
        used = sum(values[i] * c for i, c in resource_load[resource.id].items())
        limit = resource_limits[resource.id]
        resource_report.append({'id': resource.id, 'name': resource.name, 'quantity': resource.quantity,
                                'used_seconds': rounded(used), 'available_seconds': limit,
                                'utilization_percent': rounded(used / limit * 100) if limit else None})
    logistics = []
    for route in model.routes:
        trips = value(trip_vars[route.id])
        logistics.append({'id': route.id, 'name': route.name, 'trips': trips, 'transferred': value(transfer_vars[route.id]),
                          'trip_seconds': route.duration, 'trip_limit': rounded(route_limits[route.id]), 'used_seconds': rounded(trips * route.duration),
                          'distance_m': rounded(trips * (route.distance_m + route.return_distance_m))
                          if route.distance_m is not None and route.return_distance_m is not None else None})
    inventory = []
    initial_value, final_value = 0, 0
    missing_valuation = []
    wip_begin, wip_end, wip_missing = 0, 0, []
    for (location, item), index in sorted(end_vars.items()):
        stock = stocks.get((location, item))
        initial = stock.initial if stock else 0
        ending = value(index)
        valuation = items[item].inventory_value
        inventory.append({'location_id': location, 'item_id': item, 'initial': initial,
                          'supply': stock.supply if stock else 0, 'end': ending,
                          'reserve': stock.reserve if stock else 0,
                          'end_value': rounded(ending * valuation) if valuation is not None else None})
        if valuation is None:
            if initial or ending:
                missing_valuation.append(item)
        else:
            initial_value += initial * valuation
            final_value += ending * valuation
        if model.wip_location_ids is not None and location in model.wip_location_ids and items[item].include_in_wip:
            if valuation is None:
                if initial or ending:
                    wip_missing.append(item)
            else:
                wip_begin += initial * valuation
                wip_end += ending * valuation
    wip_known = model.wip_location_ids is not None and not wip_missing
    wip_value = {'status': 'estimated' if wip_known else 'unavailable',
                 'initial': rounded(wip_begin) if wip_known else None,
                 'end': rounded(wip_end) if wip_known else None,
                 'delta': rounded(wip_end - wip_begin) if wip_known else None,
                 'missing': sorted(set(wip_missing)),
                 'reason': None if model.wip_location_ids is not None else 'Не задана область учёта НЗП'}
    orders = [{'id': o.id, 'name': o.name, 'item_id': o.item_id, 'unit': items[o.item_id].unit,
               'demand': o.demand, 'accepted_expected': value(sale_vars[o.id]),
               'fulfillment_percent': rounded(value(sale_vars[o.id]) / o.demand * 100) if o.demand else None}
              for o in model.orders]
    # Не складываем килограммы, литры и штуки в единый KPI. Для одного заказа показываем себестоимость.
    total_sold = orders[0]['accepted_expected'] if len(orders) == 1 else None
    economics = {'status': 'unavailable', 'missing': missing_costs, 'revenue': None, 'total_cost': None, 'profit': None,
                 'unit_cost': None, 'currency': model.currency}
    if not missing_costs:
        revenue = sum(value(sale_vars[o.id]) * o.price for o in model.orders)
        cost_total = fixed_cost + sum(value(i) * c for i, c in variable_cost.items())
        economics = {'status': 'estimated', 'currency': model.currency, 'revenue': rounded(revenue),
                     'total_cost': rounded(cost_total), 'fixed_cost': rounded(fixed_cost),
                     'variable_cost': rounded(cost_total - fixed_cost), 'profit': rounded(revenue - cost_total),
                     'unit_cost': rounded(cost_total / total_sold) if total_sold else None, 'missing': []}
    # Насыщенное ограничение — кандидат, а не доказанная первопричина. Равенства баланса не считаем узкими местами.
    candidates = [{'type': 'operation', 'id': o['id']} for o in operations
                  if o['utilization_percent'] is not None and o['utilization_percent'] >= 99.999]
    candidates += [{'type': 'resource', 'id': r['id']} for r in resource_report
                   if r['utilization_percent'] is not None and r['utilization_percent'] >= 99.999]
    for o in operations:
        if request.integer_batches and o['cycle_limit'] > 0 and o['cycles'] + 1 > o['cycle_limit'] + 1e-6:
            if {'type': 'operation', 'id': o['id']} not in candidates:
                candidates.append({'type': 'operation', 'id': o['id']})
    # Материальные позиции с исчерпанным внешним запасом. Не маркируем транзитный нулевой остаток.
    incoming_positions = {(r.to_location_id, f.item_id) for r in model.routes for f in r.loads}
    incoming_positions |= {(o.location_id, f.item_id) for o in model.operations for f in o.outputs}
    candidates += [{'type': 'material', 'id': s.id} for s in model.stocks
                   if (s.location_id, s.item_id) not in incoming_positions
                   and s.initial + s.supply > 0 and value(end_vars[s.location_id, s.item_id]) <= s.reserve + 1e-6]
    candidates += [{'type': 'route', 'id': r['id']} for r in logistics
                   if r['trip_limit'] > 0 and (r['trips'] >= r['trip_limit'] - 1e-6
                       or request.integer_batches and r['trips'] + 1 > r['trip_limit'] + 1e-6)]
    return {'status': 'estimated', 'algorithm_version': 'udt-planning/1.0.0', 'model_id': model.id,
            'source_kind': model.source_kind, 'objective': request.objective, 'integer_batches': request.integer_batches,
            'orders': orders, 'operations': operations, 'resources': resource_report, 'logistics': logistics,
            'inventory': inventory, 'inventory_value': {'status': 'unavailable' if missing_valuation else 'estimated',
                'initial': None if missing_valuation else rounded(initial_value), 'end': None if missing_valuation else rounded(final_value),
                'delta': None if missing_valuation else rounded(final_value - initial_value), 'missing': sorted(set(missing_valuation))},
            'economics': economics, 'wip_value': wip_value, 'lead_time': lead_time(model, graph), 'bottleneck_candidates': candidates,
            'warnings': ['Агрегированный план за период, не гарантированный выпуск за смену.',
                         'Поступления и перемещения учитываются суммарно; время появления запасов и очереди не моделируются.',
                         'Вместимость запасов ограничена на конец периода, не в каждый момент времени.',
                         'Стоимость расходуемых материалов не должна дублироваться в тарифах операций.',
                         'Насыщенные ограничения — кандидаты в узкие места; спрос может ограничивать план.',
                         'Для разнородных заказов веса priority определяют сопоставимость цели max_output.']}
