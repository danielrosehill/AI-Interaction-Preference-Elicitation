---
name: write-system-prompt
description: Turn blind reply choices into a preference document and a personal system prompt or custom instructions for an AI assistant.
---

# Write the system prompt

## Inputs

`plan.json` and `responses.json` from `elicit-ai-style`.

## Data storage

Writes `user-ai-interaction-preferences.md` and `system-prompt.md` beside the inputs.

## Steps

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/interaction.py" tally <plan.json> <responses.json>`.
2. Look at the position check. If one side was chosen far more often than the other, tell the user and treat the results with caution.
3. Judge each dimension. Three cards are little evidence, so say so:
   - the same choice in every situation, with reasons that fit: **consistent**
   - different choices by situation: **depends on the situation**. Say which.
   - no preference, or reasons about something else: **open**
   - cards marked "One of them is wrong" are already left out of the counts
4. Write `user-ai-interaction-preferences.md`: summary, then each dimension with its finding, the evidence and the user's own words, then what is still open. Record the model and date.
5. Ask the user about the open and surprising findings. Their answer outranks the form.
6. Write `system-prompt.md` from the consistent and situational findings only:
   - describe the wanted behaviour, instead of listing bans
   - say when a rule applies and why, in a few words
   - write it as plain instructions to the AI, short enough to read in a minute
   - include one short example of a preferred reply if it shows something the rules don't
7. Offer the blind test: `${CLAUDE_PLUGIN_ROOT}/skills/test-system-prompt/SKILL.md`.

## Notes

Don't install the prompt anywhere, such as a CLAUDE.md file or custom instructions, unless the user asks.
