---
name: test-system-prompt
description: Blind-test a personal system prompt against the default, on messages it was not built from, to check it gives more helpful replies.
---

# Test a system prompt

## Inputs

- A system prompt file, usually `system-prompt.md` from `write-system-prompt`.
- A messages file with `held_out` messages. The starter set has 8.

## Data storage

Writes `test-plan.json`, `test-deck.json`, `test-responses.json` and `test-results.md` beside the system prompt.

## Steps

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/interaction.py" plan -o <test-plan.json> --test <system-prompt.md> [--messages <messages.json>]`
2. Tell the user the number of replies, the model and a rough cost, and wait for a yes. Use the same model as before.
3. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/interaction.py" generate <test-plan.json> --model <model>`
4. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/interaction.py" deck <test-plan.json> -o <test-deck.json>`
5. Run in the background, and wait for it to exit:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/form.py" serve <test-deck.json> --out <test-responses.json>`
6. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/interaction.py" tally <test-plan.json> <test-responses.json>`
7. Write `test-results.md` and report plainly. With 8 messages, 7 or 8 wins is good evidence, 5 or 6 is weak, and 4 or fewer means the prompt isn't helping.
8. Where the default won, read the reasons, propose a change to the prompt and test again with **new** held-out messages.

## Notes

Never move held-out messages into the main set, and never tune the prompt to a held-out message and then reuse it.
