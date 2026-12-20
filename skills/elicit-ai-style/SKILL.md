---
name: elicit-ai-style
description: "Learn how the user wants an AI to respond: they pick the more helpful of two real replies in a blind form. Then write a system prompt."
---

# Elicit AI response style

The user compares pairs of real replies to the same message. Each pair comes from two system prompts that differ in one instruction, so each choice says something specific.

## Data storage

Resolve the data folder once. `plan.json`, `deck.json`, `responses.json` and the documents go in a dated subfolder of it, such as `2026-12-20/`:

```bash
CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" PLUGIN_DATA_OVERRIDE="${user_config.data_dir}" bash "${CLAUDE_PLUGIN_ROOT}/scripts/overlay-paths.sh" dir
```

Never write inside the plugin folder.

## Steps

1. **Messages.** The starter set is `${CLAUDE_PLUGIN_ROOT}/data/messages.json`. Offer to replace it with messages the user really sends, because results are better. Keep the same format in a `messages.json` in the data folder, with `fits` naming the dimensions each message can test, and at least 8 `held_out` messages for the later test. Remove names and private details, since the messages are sent to the model provider.
2. **Dimensions.** The ten defaults are in `${CLAUDE_PLUGIN_ROOT}/data/dimensions.json`. Drop any the user has already settled. To add one, copy the file and pass it with `--dimension-file`.
3. **Plan.** The default is 3 cards per dimension, 30 in all:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/interaction.py" plan -o <plan.json> [--messages <messages.json>]`
4. **Agree the run.** Tell the user the number of replies, the model and a rough cost, and wait for a yes. Use the model they normally talk to.
5. **Generate.** Try one card first, read both replies and confirm they differ in the intended way. Then run the rest:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/interaction.py" generate <plan.json> --model <model> --limit 1`
   It needs `ANTHROPIC_API_KEY`, or `--runner openai` with `OPENAI_API_KEY` and optionally `OPENAI_BASE_URL`. Running it again fills in only missing replies.
6. **Check the replies.** Skim them all. Regenerate a card (set its replies to `null`) if a variant ignored its instruction or if one reply is factually wrong.
7. **Run the form** in the background. It opens a browser and exits when the user presses Finish:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/interaction.py" deck <plan.json> -o <deck.json>`
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/form.py" serve <deck.json> --out <responses.json>`
8. Follow `${CLAUDE_PLUGIN_ROOT}/skills/write-system-prompt/SKILL.md`.

## Notes

- Don't tell the user which dimension a card tests, or which reply came from which instruction, until they finish.
- Don't generate replies with a coding agent's CLI or subagents. They add their own context to the prompt, such as the account's email address, and it shows up in the replies.
