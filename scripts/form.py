#!/usr/bin/env python3
"""Taste elicitation form engine. Standard library only.

  form.py check   deck.json
  form.py build   deck.json -o form.html             standalone page, exports a JSON file
  form.py serve   deck.json --out responses.json     local page, saves as you go, exits on Finish
  form.py summary deck.json responses.json           tallies to write the document from

Copied from danielrosehill/Taste-Elicitation-Pattern (scripts/taste.py). Change it there first.
"""
import argparse
import base64
import collections
import http.server
import json
import mimetypes
import os
import pathlib
import sys
import threading
import webbrowser

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULTS = {
    "reactions": [
        {"id": "sounds_great", "label": "Sounds great", "tone": "positive"},
        {"id": "maybe", "label": "Maybe", "tone": "mixed"},
        {"id": "not_for_me", "label": "Not for me", "tone": "negative"},
    ],
    "familiarity": None,
    "reasons": {"positive": [], "negative": []},
}


def load_deck(path):
    path = pathlib.Path(path)
    deck = {**DEFAULTS, **json.loads(path.read_text(encoding="utf-8"))}
    errors = [f"missing '{k}'" for k in ("id", "domain", "title", "purpose", "output", "items") if not deck.get(k)]
    seen = set()
    for n, item in enumerate(deck.get("items") or [], 1):
        for key in ("id", "title"):
            if not item.get(key):
                errors.append(f"item {n}: missing '{key}'")
        if item.get("id") in seen:
            errors.append(f"item {n}: duplicate id '{item['id']}'")
        seen.add(item.get("id"))
        if "options" in item and len(item["options"]) < 2:
            errors.append(f"item {n}: 'options' needs at least two entries")
        for holder in [item, *item.get("options", [])]:
            image = holder.get("image")
            if image and not image.startswith(("data:", "https://", "http://")):
                file = path.parent / image
                if not file.is_file():
                    errors.append(f"item {n}: image not found: {image}")
                    continue
                mime = mimetypes.guess_type(file.name)[0] or "image/png"
                holder["image"] = f"data:{mime};base64,{base64.b64encode(file.read_bytes()).decode()}"
    if errors:
        sys.exit("Deck problems:\n  " + "\n  ".join(errors))
    return deck


def render(deck, saved=None, served=False):
    # 'probes' says what each card is testing, so it stays out of the page.
    public = {**deck, "items": [{k: v for k, v in i.items() if k != "probes"} for i in deck["items"]]}
    state = json.dumps({"deck": public, "saved": saved, "served": served}, ensure_ascii=False).replace("<", "\\u003c")
    return (ROOT / "templates" / "form.html").read_text(encoding="utf-8").replace("/*STATE*/null", state, 1)


def serve(deck, out, port, open_browser):
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, code, body=b"", kind="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            if not self.local() or self.path != "/":
                return self.reply(404)
            saved = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
            self.reply(200, render(deck, saved, True).encode(), "text/html")

        def do_POST(self):
            origin = f"http://127.0.0.1:{self.server.server_port}"
            if not self.local() or self.headers.get("Origin") != origin or self.path != "/responses":
                return self.reply(403)
            try:
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                assert data["deck"] == deck["id"] and isinstance(data["responses"], list)
            except (ValueError, KeyError, TypeError, AssertionError):
                return self.reply(400)
            tmp = out.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(tmp, out)
            self.reply(204)
            if data.get("complete"):
                threading.Thread(target=self.server.shutdown).start()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Form: {url}\nSaving to: {out}", flush=True)
    if open_browser:
        webbrowser.open(url)
    server.serve_forever()
    server.server_close()
    print("Finished.")


def summary(deck, data):
    items = {i["id"]: i for i in deck["items"]}
    tones = {r["id"]: r["tone"] for r in deck["reactions"]}
    rows = data["responses"]
    print(f"# {deck['title']}: {len(rows)} of {len(items)} answered\n")
    for field in ("reaction", "familiarity"):
        tally = collections.Counter(r[field] for r in rows if r.get(field))
        if tally:
            print(f"{field}: " + ", ".join(f"{k} {v}" for k, v in tally.most_common()))
    print("\n## Probes (positive / mixed / negative)")
    probes = collections.defaultdict(collections.Counter)
    for r in rows:
        for probe in items.get(r["item_id"], {}).get("probes", []):
            probes[probe][tones.get(r["reaction"], "pick")] += 1
    for probe, c in sorted(probes.items(), key=lambda x: -sum(x[1].values())):
        picks = f" (picks: {c['pick']})" if c["pick"] else ""
        print(f"- {probe}: {c['positive']} / {c['mixed']} / {c['negative']}{picks}")
    print("\n## Reasons")
    for reason, n in collections.Counter(x for r in rows for x in r.get("reasons", [])).most_common():
        print(f"- {reason}: {n}")
    print("\n## Responses")
    for r in rows:
        line = f"- {r['title']}: {r['reaction']}"
        if r.get("familiarity"):
            line += f", {r['familiarity']}"
        if r.get("reasons"):
            line += f" [{'; '.join(r['reasons'])}]"
        if r.get("comment"):
            line += f' "{r["comment"]}"'
        print(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("check", "build", "serve", "summary"):
        sub.add_parser(name).add_argument("deck")
    sub.choices["build"].add_argument("-o", "--out", required=True)
    sub.choices["serve"].add_argument("--out", required=True)
    sub.choices["serve"].add_argument("--port", type=int, default=0)
    sub.choices["serve"].add_argument("--no-open", action="store_true")
    sub.choices["summary"].add_argument("responses")
    args = parser.parse_args()
    deck = load_deck(args.deck)
    if args.cmd == "check":
        print(f"OK: {len(deck['items'])} items")
    elif args.cmd == "build":
        pathlib.Path(args.out).write_text(render(deck), encoding="utf-8")
        print(args.out)
    elif args.cmd == "serve":
        serve(deck, args.out, args.port, not args.no_open)
    else:
        summary(deck, json.loads(pathlib.Path(args.responses).read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()
