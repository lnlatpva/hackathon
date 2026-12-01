import { test } from 'node:test';
import assert from 'node:assert/strict';
import { webcrypto } from 'node:crypto';
import { newId } from '../src/lib/id.js';

test('Генерация UUID на обычном HTTP без randomUUID', () => {
  const httpCrypto = { getRandomValues: bytes => webcrypto.getRandomValues(bytes) };
  const ids = Array.from({ length: 100 }, () => newId(httpCrypto));
  assert.equal(new Set(ids).size, ids.length);
  for (const id of ids) assert.match(id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});
test('При наличии randomUUID используется штатная функция браузера', () => {
  const expected = '12345678-1234-4234-8234-123456789abc';
  assert.equal(newId({randomUUID: () => expected}), expected);
});
