// Этот файл формирует реальный запрос интерфейса без запуска браузера.
import { readFileSync } from 'node:fs';
import { normalizePlan } from '../src/workspace/schema.js';
import { buildChanges } from '../src/workspace/changes.js';
const base = normalizePlan(JSON.parse(readFileSync(new URL('../public/factory_planning_demo.json', import.meta.url))));
const projected = structuredClone(base.model);
projected.resources.find(r => r.id === 'operator-8').quantity = 2;
projected.operations.find(o => o.id === 'op-8').channels = 2;
console.log(JSON.stringify({ base, changes: buildChanges(base.model, projected, 'Второе независимое рабочее место') }));
