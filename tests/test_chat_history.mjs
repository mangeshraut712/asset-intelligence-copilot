import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../web/index.html', import.meta.url), 'utf8');
const start = source.indexOf('/* chats (client-side history, per user) */');
const end = source.indexOf('/* composer */', start);
assert.ok(start >= 0 && end > start);

function setup(raw) {
  const nodes = {
    user: { value: 'sample' },
    hist: { innerHTML: '', querySelectorAll: () => [] },
    vtitle: { textContent: '' },
  };
  const localStorage = { chats_sample: raw };
  const app = vm.runInNewContext(
    "let chat = { id: 'new', title: '', items: [] };\n" +
      source.slice(start, end) + '\n({ renderHist, persist })',
    { localStorage, $: id => nodes[id], esc: String },
  );
  return { ...app, nodes, localStorage };
}

test('invalid saved history does not prevent keeping new replies', () => {
  for (const raw of ['[', 'null', '{}', '[null]', '[{}]']) {
    const { nodes, localStorage, renderHist, persist } = setup(raw);
    renderHist();
    assert.match(nodes.hist.innerHTML, /No conversations yet/);
    assert.equal(localStorage.chats_sample, raw);
    persist({ q: 'First sample' });
    persist({ q: 'Second sample' });
    const saved = JSON.parse(localStorage.chats_sample);
    assert.equal(saved.length, 1);
    assert.deepEqual(saved[0].items.map(item => item.q), ['First sample', 'Second sample']);
  }
});

test('saving a new reply keeps existing valid history', () => {
  const previous = { id: 'prior', title: 'Previous sample', items: [{ q: 'Past sample' }] };
  const { localStorage, persist } = setup(JSON.stringify([null, previous, {}]));
  persist({ q: 'New sample' });
  assert.deepEqual(JSON.parse(localStorage.chats_sample)[1], previous);
});
