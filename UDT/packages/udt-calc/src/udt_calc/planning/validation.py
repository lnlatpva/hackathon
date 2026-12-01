"""Проверки связей между объектами. Pydantic проверяет типы, этот модуль — смысл."""

import networkx as nx

def unique(items, label):
    if len(items) != len(set(items)):
        raise ValueError(f'Повторяющиеся идентификаторы: {label}')

def validate(model):
    # Без этого признака отсутствие записи о запасе нельзя интерпретировать как ноль.
    if not model.inventory_complete:
        raise ValueError('Не подтверждена полнота сведений о начальных запасах и поступлениях')
    groups = ('items', 'locations', 'stocks', 'resources', 'operations', 'routes', 'orders', 'cost_rules')
    ids = {}
    for group in groups:
        values = [obj.id for obj in getattr(model, group)]
        unique(values, group)
        ids[group] = set(values)

    def known(group, value):
        if value not in ids[group]:
            raise ValueError(f'Неизвестный объект {group}: {value}')

    def flows(values):
        unique([f.item_id for f in values], 'материалы внутри одного списка')
        for f in values:
            known('items', f.item_id)

    unique([(s.location_id, s.item_id) for s in model.stocks], 'позиции запасов')
    for stock in model.stocks:
        known('locations', stock.location_id)
        known('items', stock.item_id)
    for resource in model.resources:
        if resource.downtime_seconds_per_unit > model.period_seconds:
            raise ValueError(f'Простой ресурса {resource.id} больше периода')

    # Материальные состояния должны различаться: сырьё, подсборка, готовое изделие.
    # Циклическая доработка требует отдельной модели; иначе баланс может завысить выпуск.
    material_graph = nx.DiGraph()
    material_graph.add_nodes_from(ids['items'])
    for op in model.operations:
        known('locations', op.location_id)
        flows(op.inputs)
        flows(op.outputs)
        unique([s.id for s in op.steps], f'элементы операции {op.id}')
        unique([w.resource_id for w in op.work], f'ресурсы операции {op.id}')
        for work in op.work:
            known('resources', work.resource_id)
        if op.downtime_seconds > model.period_seconds:
            raise ValueError(f'Простой операции {op.id} больше периода')
        for inp in op.inputs:
            for out in op.outputs:
                material_graph.add_edge(inp.item_id, out.item_id)
    if not nx.is_directed_acyclic_graph(material_graph):
        raise ValueError('Обнаружен цикл преобразования материалов; задайте отдельные состояния полуфабрикатов')
    for route in model.routes:
        known('locations', route.from_location_id)
        known('locations', route.to_location_id)
        flows(route.loads)
        unique(list(route.resource_ids), f'ресурсы маршрута {route.id}')
        for rid in route.resource_ids:
            known('resources', rid)
    for order in model.orders:
        known('items', order.item_id)
        known('locations', order.location_id)
    if model.wip_location_ids is not None:
        unique(list(model.wip_location_ids), 'область НЗП')
        for location in model.wip_location_ids:
            known('locations', location)
    for rule in model.cost_rules:
        if rule.basis == 'external_quantity':
            if rule.quantity is None or rule.target_id is not None:
                raise ValueError(f'Статья {rule.id}: нужно количество без target_id')
        else:
            group = {'resource_hour': 'resources', 'distance_m': 'routes', 'accepted_unit': 'orders'}[rule.basis]
            known(group, rule.target_id)
            if rule.quantity is not None:
                raise ValueError(f'Статья {rule.id}: количество рассчитывается автоматически')
            if rule.basis == 'distance_m':
                route = next(r for r in model.routes if r.id == rule.target_id)
                if route.distance_m is None or route.return_distance_m is None:
                    raise ValueError(f'Статья {rule.id}: неизвестно расстояние рейса')
    predecessors = nx.DiGraph()
    predecessors.add_nodes_from(ids['operations'])
    unique([(p.before_id, p.after_id) for p in model.precedence], 'предшествования')
    for p in model.precedence:
        known('operations', p.before_id)
        known('operations', p.after_id)
        predecessors.add_edge(p.before_id, p.after_id)
    if not nx.is_directed_acyclic_graph(predecessors):
        raise ValueError('Цикл предшествований операций')
    if model.target_operation_id is not None:
        known('operations', model.target_operation_id)
    return predecessors