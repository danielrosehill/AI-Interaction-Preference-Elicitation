#!/usr/bin/env python3
"""Build and read blind comparisons of AI reply styles. Standard library only.

  interaction.py plan -o plan.json [--per 3] [--dimensions length,tone] [--messages my-messages.json]
  interaction.py plan -o test-plan.json --test system-prompt.md      new prompt against the default
  interaction.py generate plan.json --model MODEL [--runner anthropic|openai] [--limit N]
  interaction.py deck plan.json -o deck.json                         then run scripts/form.py serve
  interaction.py tally plan.json responses.json

Runners: 'anthropic' needs ANTHROPIC_API_KEY. 'openai' works with any OpenAI-compatible endpoint: set
OPENAI_API_KEY, and OPENAI_BASE_URL if it isn't https://api.openai.com/v1.
"""
import argparse
import collections
import concurrent.futures
import json
import os
import pathlib
import random
import sys
import urllib.error
import urllib.request

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
SITUATIONS = {"quick": "Quick question", "technical": "Technical", "writing": "Writing",
              "decision": "Decision", "personal": "Personal", "learning": "Learning"}
WRONG = "One of them is wrong"
REASONS = {
    "positive": ["Got to the point", "Right amount of detail", "Easier to read", "Sounded natural",
                 "Told me something useful", "Understood what I needed"],
    "negative": ["The other was too long", "The other left things out", "The other sounded like a script",
                 "The other overstepped", "The other should have just acted", WRONG],
}


def read(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def write(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def card(dimension, message, variants, flip):
    options = [{"id": v, "system": s, "reply": None} for v, s in variants]
    return {"id": f"{dimension}--{message['id']}", "dimension": dimension, "situation": message["situation"],
            "message": message["text"], "options": options[::-1] if flip else options}


def plan(args):
    spec = read(args.dimension_file or DATA / "dimensions.json")
    bank = read(args.messages or DATA / "messages.json")
    rng = random.Random(args.seed)
    cards = []
    if args.test:
        new = pathlib.Path(args.test).read_text(encoding="utf-8").strip()
        pool = bank.get("held_out") or sys.exit("The messages file has no 'held_out' messages to test with.")
        flips = [n % 2 == 0 for n in range(len(pool))]
        rng.shuffle(flips)
        cards = [card("system-prompt", m, [("default", spec["base"]), ("new", new)], f) for m, f in zip(pool, flips)]
    else:
        wanted = args.dimensions.split(",") if args.dimensions else [d["id"] for d in spec["dimensions"]]
        unknown = set(wanted) - {d["id"] for d in spec["dimensions"]}
        if unknown:
            sys.exit(f"Unknown dimensions: {', '.join(sorted(unknown))}")
        used = collections.Counter()
        columns = []
        for dim in (d for d in spec["dimensions"] if d["id"] in wanted):
            fits = [m for m in bank["messages"] if dim["id"] in m["fits"]]
            rng.shuffle(fits)
            chosen, situations = [], collections.Counter()
            while fits and len(chosen) < args.per:  # spread over situations, then over messages
                pick = min(fits, key=lambda m: (situations[m["situation"]], used[m["id"]]))
                fits.remove(pick)
                chosen.append(pick)
                situations[pick["situation"]] += 1
                used[pick["id"]] += 1
            if len(chosen) < args.per:
                print(f"Note: only {len(chosen)} messages fit '{dim['id']}'", file=sys.stderr)
            if len(situations) < min(3, args.per):
                print(f"Note: '{dim['id']}' covers only {len(situations)} situations", file=sys.stderr)
            hint = " " + spec["length_hint"] if dim["match_length"] else ""
            variants = [(v["id"], f"{spec['base']} {v['instruction']}{hint}") for v in dim["variants"]]
            first = rng.random() < 0.5
            columns.append([card(dim["id"], m, variants, (n % 2 == 0) == first) for n, m in enumerate(chosen)])
        for n in range(args.per):  # one card per dimension each round
            row = [c[n] for c in columns if n < len(c)]
            rng.shuffle(row)
            cards += row
    write(args.out, {"kind": "test" if args.test else "elicit", "seed": args.seed, "model": None, "cards": cards})
    print(f"{args.out}: {len(cards)} cards, {sum(len(c['options']) for c in cards)} replies to generate")


def post(url, headers, body):
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request, timeout=300) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"HTTP {error.code}: {error.read().decode(errors='replace')[:300]}") from None


def ask_anthropic(model, system, message):
    reply = post("https://api.anthropic.com/v1/messages",
                 {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                 {"model": model, "max_tokens": 8000, "system": system, "messages": [{"role": "user", "content": message}]})
    usage = reply["usage"]
    return "".join(b["text"] for b in reply["content"] if b["type"] == "text"), usage["input_tokens"], usage["output_tokens"]


def ask_openai(model, system, message):
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    reply = post(f"{base}/chat/completions", {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                 {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": message}]})
    usage = reply.get("usage") or {}
    return reply["choices"][0]["message"]["content"], usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)


def generate(args):
    data = read(args.plan)
    if data["model"] not in (None, args.model):
        sys.exit(f"This plan already has replies from {data['model']}. Use one model per plan.")
    cards = data["cards"][:args.limit]
    todo = [(c, o) for c in cards for o in c["options"] if not o["reply"]]
    runner, key = {"anthropic": (ask_anthropic, "ANTHROPIC_API_KEY"), "openai": (ask_openai, "OPENAI_API_KEY")}[args.runner]
    if not os.environ.get(key):
        sys.exit(f"Set {key} first.")
    tokens_in, tokens_out, failed = 0, 0, 0
    with concurrent.futures.ThreadPoolExecutor(args.parallel) as pool:
        jobs = {pool.submit(runner, args.model, o["system"], c["message"]): (c, o) for c, o in todo}
        for job in concurrent.futures.as_completed(jobs):
            c, o = jobs[job]
            try:
                text, used_in, used_out = job.result()
                if not (text or "").strip():
                    raise RuntimeError("empty reply")
                o["reply"] = text.strip()
                tokens_in += used_in
                tokens_out += used_out
                data["model"] = args.model
                write(args.plan, data)
            except Exception as error:
                failed += 1
                print(f"{c['id']} ({o['id']}): {error}", file=sys.stderr)
    print(f"{len(todo) - failed} replies written, {failed} failed, {tokens_in} tokens in, {tokens_out} out")
    if failed:
        sys.exit(1)


def deck(args):
    data = read(args.plan)
    ready = [c for c in data["cards"] if all(o["reply"] for o in c["options"])]
    if not ready:
        sys.exit("No card has all its replies yet. Run generate first.")
    test = data["kind"] == "test"
    write(args.out, {
        "id": pathlib.Path(args.plan).stem + f"-{data['seed']}", "domain": "ai-interaction",
        "title": "Which reply is more helpful?", "question": "Which is more helpful to you?", "format": "markdown",
        "purpose": "Testing a system prompt against the default" if test else "Writing a system prompt for how an AI should respond",
        "output": "test-results.md" if test else "user-ai-interaction-preferences.md", "reasons": REASONS,
        "items": [{"id": c["id"], "title": c["message"], "subtitle": SITUATIONS.get(c["situation"], c["situation"]),
                   "probes": [c["dimension"]],
                   "options": [{"id": o["id"], "text": o["reply"]} for o in c["options"]]} for c in ready]})
    print(f"{args.out}: {len(ready)} cards" + (f" ({len(data['cards']) - len(ready)} left out, replies missing)" if len(ready) < len(data["cards"]) else ""))


def tally(args):
    data, answers = read(args.plan), read(args.responses)["responses"]
    cards = {c["id"]: c for c in data["cards"]}
    wins, places, sides = collections.defaultdict(collections.Counter), collections.defaultdict(list), collections.Counter()
    for a in answers:
        c = cards.get(a["item_id"])
        if not c:
            continue
        choice = a["reaction"].removeprefix("option:")
        if WRONG in a.get("reasons", []):  # about accuracy, so it says nothing about style
            wins[c["dimension"]]["left out as wrong"] += 1
            continue
        wins[c["dimension"]][choice] += 1
        places[c["dimension"]].append((c["situation"], choice, a))
        for n, o in enumerate(c["options"]):
            if o["id"] == choice:
                sides["AB"[n] if n < 2 else str(n + 1)] += 1
    print(f"{len(answers)} of {len(cards)} cards answered. Replies by {data['model']}.")
    print("Position check: " + ", ".join(f"{k} chosen {v}" for k, v in sorted(sides.items())))
    for dimension, counts in wins.items():
        ids = [o["id"] for o in next(c for c in cards.values() if c["dimension"] == dimension)["options"]]
        extra = [f"{k} {counts[k]}" for k in ("no_preference", "neither", "left out as wrong") if counts[k]]
        print(f"\n## {dimension}: " + ", ".join([f"{i} {counts[i]}" for i in sorted(ids)] + extra))
        for situation, choice, a in places[dimension]:
            print(f"- {situation}: {choice}" + (f" [{'; '.join(a['reasons'])}]" if a.get("reasons") else "")
                  + (f' "{a["comment"]}"' if a.get("comment") else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--per", type=int, default=3, help="cards per dimension")
    p.add_argument("--dimensions", help="comma-separated ids; default is all")
    p.add_argument("--messages", help="your own messages file")
    p.add_argument("--dimension-file", help="your own dimensions file")
    p.add_argument("--test", metavar="PROMPT.md", help="compare this system prompt with the default")
    p.add_argument("--seed", type=int, default=1)
    g = sub.add_parser("generate")
    g.add_argument("plan")
    g.add_argument("--model", required=True)
    g.add_argument("--runner", choices=["anthropic", "openai"], default="anthropic")
    g.add_argument("--limit", type=int, help="only the first N cards")
    g.add_argument("--parallel", type=int, default=4)
    d = sub.add_parser("deck")
    d.add_argument("plan")
    d.add_argument("-o", "--out", required=True)
    t = sub.add_parser("tally")
    t.add_argument("plan")
    t.add_argument("responses")
    args = parser.parse_args()
    {"plan": plan, "generate": generate, "deck": deck, "tally": tally}[args.cmd](args)


if __name__ == "__main__":
    main()
