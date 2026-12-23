# ai-visibility-check

The server half of the free AI visibility checker at
<https://checkengineseo.com/tools/ai-visibility-checker/>. `POST /check` takes a business name, a city and a type of
work. It asks one OpenAI model and one Anthropic model who they would recommend, and says whether the name came back.

Only the city and type of work go to the two companies. The name is compared here.

## Limits

- Three new checks per visitor per UTC day. One IPv6 /64 block counts as one visitor.
- `MONTHLY_REQUEST_CAP` model calls per UTC month for everyone together. Each new check makes two. A failed call counts.
- At the cap the answer is `Free checks are used up this month.` until the next UTC month.
- A result is kept for seven days, so a repeat check costs nothing.

## The most a month can cost

| Model | Input, per million tokens | Output, per million tokens | Read on 23 December 2026 at |
| --- | --- | --- | --- |
| `gpt-6.2-sol` | $2.50 (the cache write price; plain input is $2.00) | $10.00 | <https://developers.openai.com/api/docs/models/gpt-6.2-sol> |
| `claude-sonnet-5-6` | $2.00 | $10.00 | <https://platform.claude.com/docs/en/models/sonnet-5-6/overview> |

The sum uses the higher input price for both and assumes every call uses every token it may:

- Input: the instructions and the two longest fields allowed, taken as 700 tokens.
  Control characters are refused, because JSON writes each as six. 700 x $2.50 / 1,000,000 = $0.00175.
- The OpenAI call names the standard price tier, so a project default can't raise the price.
- Output, thinking included, stops at 2,000 tokens. 2,000 x $10 / 1,000,000 = $0.02.
- One call costs at most $0.02175, so 900 calls cost at most $19.58.

A test fails if the cap or the token limit takes this over $20. Do the sum again before changing a model.

## Setup

1. Put the KV namespace id in `wrangler.toml` under `CACHE`.
2. Set the secrets `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` with `wrangler secret put`.
3. `npm run deploy`. With no key set, the checker answers that it is closed and calls nobody.
