import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';

const html = readFileSync(new URL('../web/index.html', import.meta.url), 'utf8');
const drawer = html.split('/* evidence drawer */')[1].split('/* briefing & memory */')[0];

function fixture() {
  const nodes = {};
  const requests = [];
  for (const key of ['drawer', 'dscrim', 'dt', 'db']) {
    nodes[key] = {
      classList: { add() {}, remove() {} },
      querySelector: (selector) => selector === 'mark' ? null : { focus() {} },
    };
  }
  const { ev, closeDrawer } = runInNewContext(drawer + '\n({ev, closeDrawer})', {
    document: { addEventListener() {}, activeElement: null },
    $: (key) => nodes[key],
    esc: String,
    fetch: () => new Promise((resolve, reject) => requests.push({
      answer: (kind) => resolve({ json: async () => ({ kind }) }),
      fail: () => reject(new Error('offline')),
    })),
  });
  return { ev, closeDrawer, nodes, requests };
}

test('a slower previous citation cannot overwrite the selected evidence', async () => {
  const { ev, nodes, requests } = fixture();
  const slow = ev('INS-2026-001');
  const fast = ev('INS-2026-002');
  requests[1].answer('Second inspection');
  await fast;
  requests[0].answer('First inspection');
  await slow;
  assert.equal(nodes.dt.textContent, 'INS-2026-002');
  assert.match(nodes.db.innerHTML, /Second inspection/);
});

test('an old error cannot replace the result after closing and reopening a citation', async () => {
  const { ev, closeDrawer, nodes, requests } = fixture();
  const stale = ev('INS-2026-001');
  closeDrawer();
  const current = ev('INS-2026-001');
  requests[1].answer('Reopened inspection');
  await current;
  requests[0].fail();
  await stale;
  assert.equal(nodes.db.textContent, undefined);
  assert.match(nodes.db.innerHTML, /Reopened inspection/);
});

test('the selected citation still reports its own load error', async () => {
  const { ev, nodes, requests } = fixture();
  const current = ev('INS-2026-001');
  requests[0].fail();
  await current;
  assert.equal(nodes.db.textContent, 'Could not load evidence.');
});
