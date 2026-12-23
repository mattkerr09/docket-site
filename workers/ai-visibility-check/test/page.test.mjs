import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';

function setup() {
  const html = readFileSync(new URL('../../../site/tools/ai-visibility-checker/index.html', import.meta.url), 'utf8');
  const script = html.match(/<script>\s*(\(function \(\) \{\s*const form = document\.getElementById\('visibility-form'\);[\s\S]*?)<\/script>/)[1];
  const button = { disabled: true };
  const fields = { name: 'Sample Shop', city: 'Test City', category: 'Bike Repair' };
  let submit;
  const form = {
    dataset: { endpoint: 'https://worker.example/check' },
    querySelector: () => button,
    addEventListener: (_, callback) => { submit = callback; },
  };
  const status = { replaceChildren(...lines) { this.lines = lines; } };
  const next = { hidden: true };
  let sent;
  let respond;
  const response = new Promise(resolve => { respond = resolve; });
  const fetch = (_, options) => {
    sent = JSON.parse(options.body);
    return response;
  };
  runInNewContext(script, {
    window: { fetch }, fetch,
    document: {
      getElementById: id => id === 'visibility-form' ? form : id === 'checker-next' ? next : status,
      createElement: () => ({}),
    },
    FormData: class { constructor() { return Object.entries(fields); } },
  });
  return { fields, status, next, submit, respond, sent: () => sent };
}

test('results identify the submitted details after the form is edited', async () => {
  const { fields, status, next, submit, respond, sent } = setup();
  const pending = submit({ preventDefault() {} });
  fields.name = 'Later Shop';
  fields.city = 'Other City';
  fields.category = 'Car Repair';
  respond(Response.json({ results: {
    openai: { status: 'named', others: [] },
    anthropic: { status: 'not named', others: [] },
  } }));
  await pending;

  assert.deepEqual(sent(), { name: 'Sample Shop', city: 'Test City', category: 'Bike Repair' });
  const text = status.lines.map(line => line.textContent).join('\n');
  assert.match(text, /Sample Shop/);
  assert.match(text, /Test City/);
  assert.match(text, /Bike Repair/);
  assert.match(text, /OpenAI: Named/);
  assert.equal(next.hidden, false);
  assert.doesNotMatch(text, /Later Shop|Other City|Car Repair/);
});

test('an unclear model result says the business could not be checked', async () => {
  const { status, submit, respond } = setup();
  const pending = submit({ preventDefault() {} });
  respond(Response.json({ results: {
    openai: { status: 'unclear', others: [] },
    anthropic: { status: 'not named', others: [] },
  } }));
  await pending;

  const text = status.lines.map(line => line.textContent).join('\n');
  assert.match(text, /OpenAI: Could not check/);
  assert.match(text, /Anthropic: Not named/);
});

test('a used-up month and a closed worker are said in plain words', async () => {
  for (const [body, words] of [
    [{ open: false, error: 'Free checks are used up this month.' }, 'Free checks are used up this month.'],
    [{ open: false }, 'The checker is resting right now. Try again later.'],
  ]) {
    const { status, submit, respond } = setup();
    const pending = submit({ preventDefault() {} });
    respond(Response.json(body, { status: 503 }));
    await pending;
    assert.equal(status.textContent, words);
  }
});
