"""Оценка первого прохождения по явно заданным предшествованиям."""

import networkx as nx

def lead_time(model, graph):
    target = model.target_operation_id
    if not target or not model.precedence_complete:
        return {'value': None, 'status': 'unavailable', 'reason': 'Не задана цель или не подтверждены все предшествования'}
    relevant = nx.ancestors(graph, target) | {target}
    operations = {o.id: o for o in model.operations}
    links = {(p.before_id, p.after_id): p for p in model.precedence}
    finish, paths = {}, {}
    for node in nx.topological_sort(graph):
        if node not in relevant:
            continue
        ready, best_path = 0, ()
        for parent in graph.predecessors(node):
            link = links[parent, node]
            if link.transit_seconds is None or link.waiting_seconds is None:
                return {'value': None, 'status': 'unavailable', 'reason': f'Неизвестно время перехода {parent} → {node}'}
            arrival = finish[parent] + link.transit_seconds + link.waiting_seconds
            if not best_path or arrival > ready:
                ready, best_path = arrival, paths[parent]
        finish[node] = ready + operations[node].duration
        paths[node] = best_path + (node,)
    # В параллельных ветвях возможна конкуренция за общих работников и оборудование.
    warnings = []
    nodes = sorted(relevant)
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            if nx.has_path(graph, a, b) or nx.has_path(graph, b, a):
                continue
            ra = {w.resource_id for w in operations[a].work}
            rb = {w.resource_id for w in operations[b].work}
            if ra & rb or (not ra or not rb) and not model.assume_independent_resources:
                warnings.append(f'{a} / {b}: независимость ресурсов не подтверждена')
    return {'value': finish[target], 'unit': 's', 'status': 'estimated', 'critical_path': paths[target],
            'warnings': warnings, 'reason': 'Оценка по предшествованиям, без календаря, разгона и накопления транспортной партии'}