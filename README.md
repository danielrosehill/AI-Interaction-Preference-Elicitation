# AI Interaction Preference Elicitation

[![Idea: Documentation](https://img.shields.io/badge/Idea-Documentation-123f5c)](https://github.com/danielrosehill/AI-Interaction-Preference-Elicitation)
[![Domain: Agentic AI](https://img.shields.io/badge/Domain-Agentic%20AI-2f7a86)](https://github.com/danielrosehill/AI-Interaction-Preference-Elicitation)
[![Topic: System Prompts](https://img.shields.io/badge/Topic-System%20Prompts-2f7a86)](https://github.com/danielrosehill/AI-Interaction-Preference-Elicitation)

Find out how you want an AI to respond by choosing between real replies, then turn your choices into a system prompt.

![The form showing a message and two unlabelled replies](docs/form.png)

**Try it:** download [`form.html`](examples/sample/form.html) and open it in a browser. It has four real comparisons.

## The idea

Most people can't write a good system prompt for how they want an AI to behave. They ask it to "be concise", then find the replies too short. They can, however, look at two replies to the same message and say which one helped more.

So don't ask people to describe the style they want. Show them pairs of real replies, record which they choose and why, and have an AI write the system prompt from the evidence.

This is the [taste elicitation pattern](https://github.com/danielrosehill/Taste-Elicitation-Pattern) applied to AI behaviour. It has its own repo because it needs three things that other kinds of taste don't: controlled reply generation, a set of test messages, and a test of the result.

## How it works

1. **Plan.** Each card pairs a realistic message with two system prompts that differ in one instruction.
2. **Generate.** A model answers each message under both prompts.
3. **Choose.** You see the replies as A and B, pick the more helpful one and say why. The form doesn't show what is being tested.
4. **Write.** The agent turns your choices into a preference document, then a system prompt.
5. **Test.** The new prompt competes blind against the default, on messages it wasn't built from.

## What gets tested

| Dimension | One reply | The other |
|---|---|---|
| Length | The answer only | Reasoning and background too |
| Opening | Straight to the answer | Acknowledges you first |
| Structure | Plain paragraphs | Headings, bullets and tables |
| Tone | Matter-of-fact | Warm and conversational |
| Uncertainty | One plain best answer | Confidence stated for each claim |
| Ambiguity | Assumes and answers | Asks first |
| Disagreement | Does it and mentions a concern | Challenges the plan first |
| Initiative | Only what was asked | Adds a useful next step |
| Options | One recommendation | Alternatives with trade-offs |
| Assumed knowledge | Expert | Newcomer |

Each is tested in three different situations, drawn from quick questions, technical work, writing, decisions, personal messages and learning. The same person may want blunt answers about code and a softer reply to bad news, and the system prompt should say so.

The exact instructions are in [`data/dimensions.json`](data/dimensions.json) and the messages in [`data/messages.json`](data/messages.json). Both can be replaced with your own.

## Keeping the comparison fair

- **One difference at a time.** Otherwise a choice can't be explained.
- **Similar length**, unless length is what is being tested. Both prompts get the same length hint.
- **Balanced sides.** Each instruction appears as A and as B, and the results show how often each side was chosen.
- **Real replies.** Replies written to illustrate a style tend to be caricatures.
- **No extra context.** Replies come straight from the model API. Coding-agent CLIs can add details of their own, such as your email address, which then leak into the replies.
- **Wrong is not a style.** You can flag a reply as wrong, and that card is left out.

## Use the plugin

```bash
claude plugin marketplace add danielrosehill/Claude-Code-Plugins
claude plugin install ai-interaction-preferences@danielrosehill
```

Then ask: "work out how I want an AI to respond to me".

- `elicit-ai-style` plans the cards, generates the replies and opens the form.
- `write-system-prompt` writes the preference document and the system prompt.
- `test-system-prompt` runs the blind test.

Or run it by hand with Python 3 and an API key:

```bash
export ANTHROPIC_API_KEY=...   # or --runner openai with OPENAI_API_KEY and OPENAI_BASE_URL
python3 scripts/interaction.py plan -o plan.json
python3 scripts/interaction.py generate plan.json --model claude-sonnet-5-5
python3 scripts/interaction.py deck plan.json -o deck.json
python3 scripts/form.py serve deck.json --out responses.json
python3 scripts/interaction.py tally plan.json responses.json
```

The default plan has 30 cards, which means 60 short replies. Messages are sent to the model provider, so leave private details out of them. The form and your answers stay on your machine.

## Why it might work

- Choosing is easier than describing, and it shows preferences you didn't know you had.
- The result is plain text that works in any assistant accepting a system prompt or custom instructions.
- Each rule traces back to choices you made, so you can see why it is there and remove it.

## Open questions

- Are three cards per dimension enough? They show a direction, not proof.
- Do people choose in a form what they would want on the tenth reply of the day? Warm openings may wear thin.
- Does a prompt built on one model's replies carry over to another model?
- How should behaviour over a longer conversation be tested, such as progress reports or how an AI handles its own mistakes? Single replies can't show it.

## Prior art

- Pairwise comparison of replies is how preference data is commonly collected for training language models. There, the choices of many people shape one model. Here, one person's choices shape one system prompt.
- [Eliciting Human Preferences with Language Models](https://arxiv.org/abs/2310.11589) (Li et al., 2023) has a language model draw out preferences through questions and examples.

## Status

As of 2026-12-20 the plugin works from plan to form to tally, and the [sample](examples/sample/) has four cards with replies from `claude-sonnet-5-5`. Nobody has yet done a full 30-card run, so whether the resulting prompt beats the default is untested.
