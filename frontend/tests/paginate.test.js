import test from 'node:test';
import assert from 'node:assert/strict';
import { fetchAllPages } from '../src/lib/paginate.js';

test('fetchAllPages returns empty array when fetchPage returns empty array', async () => {
  let calls = 0;
  const items = await fetchAllPages(async ({ skip, limit }) => {
    calls += 1;
    assert.equal(skip, 0);
    assert.equal(limit, 500);
    return [];
  });

  assert.deepEqual(items, []);
  assert.equal(calls, 1);
});

test('fetchAllPages handles partial last page and stops', async () => {
  const totalItems = 550;
  const data = Array.from({ length: totalItems }, (_, i) => ({ id: i + 1 }));

  let calls = 0;
  const items = await fetchAllPages(async ({ skip, limit }) => {
    calls += 1;
    return data.slice(skip, skip + limit);
  }, 500);

  assert.equal(items.length, 550);
  assert.equal(calls, 2);
  assert.equal(items[0].id, 1);
  assert.equal(items[549].id, 550);
});

test('fetchAllPages handles exact multiple of pageSize and stops on subsequent empty page', async () => {
  const totalItems = 1000;
  const data = Array.from({ length: totalItems }, (_, i) => ({ id: i + 1 }));

  let calls = 0;
  const items = await fetchAllPages(async ({ skip, limit }) => {
    calls += 1;
    return data.slice(skip, skip + limit);
  }, 500);

  assert.equal(items.length, 1000);
  assert.equal(calls, 3); // 500 + 500 + 0
});

test('fetchAllPages respects maxPages cap to prevent runaway fetching', async () => {
  let calls = 0;
  const items = await fetchAllPages(
    async () => {
      calls += 1;
      return Array.from({ length: 10 }, (_, i) => ({ id: calls * 100 + i }));
    },
    10,
    5
  );

  assert.equal(calls, 5);
  assert.equal(items.length, 50);
});
