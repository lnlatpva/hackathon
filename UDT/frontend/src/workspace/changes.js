import { allowedScenarioFields, schemas } from './schema.js';
// Сценарий редактируется как копия модели. Перед отправкой строим изменения по идентификаторам.
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
export function buildChanges(base, projected, reason) {
    const changes = [];
    const values = {};
    for (const key of allowedScenarioFields)
        if (!equal(base[key], projected[key]))
            values[key] = projected[key];
    if (Object.keys(values).length)
        changes.push({ action: 'update', entity: 'model', entity_id: base.id, values, reason });
    for (const entity of Object.keys(schemas).filter(k => k !== 'precedence')) {
        const before = new Map(base[entity].map(row => [row.id, row]));
        const after = new Map(projected[entity].map(row => [row.id, row]));
        for (const [id, row] of after) {
            const old = before.get(id);
            const fields = Object.fromEntries(Object.entries(row).filter(([k, v]) => !['id', 'source'].includes(k) && (!old || !equal(old[k], v))));
            if (!old || Object.keys(fields).length)
                changes.push({ action: old ? 'update' : 'add', entity, entity_id: id, values: fields, reason });
        }
        for (const id of before.keys())
            if (!after.has(id))
                changes.push({ action: 'remove', entity, entity_id: id, values: {}, reason });
    }
    return changes;
}
