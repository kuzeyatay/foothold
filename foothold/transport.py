"""Explicit, single-model runs. A checkpoint contains outputs, never credentials."""
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

from .dataset import compact, decode, fingerprint, lines, text
from .measurement import counters, measured


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def endpoint(value, chatmock):
    base = value.rstrip("/")
    parts = urlsplit(base)
    if (not parts.hostname or parts.scheme not in ("http", "https") or parts.username is not None
            or parts.password is not None or parts.query or parts.fragment):
        raise ValueError("Supply an explicit API base URL without credentials or query parameters")
    if chatmock and not re.fullmatch(r"http://127\.0\.0\.1:[0-9]+/v1", base):
        raise ValueError("ChatMock mode needs its running loopback /v1 address")
    return base


def verify_list(data, model, chatmock):
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        raise ValueError("Server returned an invalid model list")
    if not any(item.get("id") == model and (not chatmock or item.get("owned_by") == "chatgpt")
               for item in data.get("data", []) if isinstance(item, dict)):
        raise ValueError(f"Requested model unavailable on the configured server: {model}")


def payload(model, messages, effort, chatmock):
    body = {"model": model, "messages": messages, "stream": False}
    if effort:
        body["reasoning_effort"] = effort
    if chatmock:
        # Bypass the council and prohibit tool calls. A model is never
        # allowed to substitute a different writer or reader.
        body.update(store=False, tools=[{"type": "function", "function": {
            "name": "noop", "description": "Disabled.",
            "parameters": {"type": "object", "properties": {}}}}], tool_choice="none")
    return body


def verified(response, model, elapsed):
    if not isinstance(response, dict) or response.get("model") != model:
        raise ValueError("The server did not confirm the requested model")
    choices = response.get("choices")
    if (not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict)
            or choices[0].get("finish_reason") != "stop" or not isinstance(choices[0].get("message"), dict)):
        raise ValueError("One complete text response required")
    message = choices[0].get("message") or {}
    if message.get("tool_calls") or message.get("function_call") or message.get("refusal"):
        raise ValueError("Unexpected tool or refusal")
    row = {"text": text(message.get("content"), "completion"), "model": model,
           "elapsed_ms": elapsed, "usage": {} if response.get("usage") is None else response["usage"],
           "tool_calls": 0}
    counters(row)
    return row


class Endpoint:
    def __init__(self, model, effort, chatmock):
        self.model = text(model, "explicit model ID")
        self.base = endpoint(os.environ.get("FOOTHOLD_URL", ""), chatmock)
        self.effort = effort
        self.chatmock = chatmock
        self.opener = build_opener(NoRedirect, ProxyHandler({})) if chatmock else build_opener(NoRedirect)
        self.headers = {"Content-Type": "application/json"}
        key = os.environ.get("FOOTHOLD_API_KEY")
        if key:
            self.headers["Authorization"] = "Bearer " + key

    def request(self, route, body=None):
        data = compact(body).encode("utf8") if body is not None else None
        req = Request(self.base + route, data, self.headers)
        with self.opener.open(req, timeout=240) as r:
            return decode(r.read())

    def preflight(self):
        verify_list(self.request("/models"), self.model, self.chatmock)
        print(f"Verified {self.model} on {self.base}", file=sys.stderr, flush=True)

    def ask(self, messages):
        body = payload(self.model, messages, self.effort, self.chatmock)
        start = time.monotonic()
        response = self.request("/chat/completions", body)
        elapsed = round(1000 * (time.monotonic() - start))
        return verified(response, self.model, elapsed)


class Journal:
    """Cache valid results. Keep failed parse costs separate from usable answers."""

    def __init__(self, path, run, model, resume):
        self.path = Path(path)
        self.model = model
        self.rows = {}
        self.rejected = []
        self.used = set()
        self.hits = 0
        self.run = fingerprint(run)
        if resume:
            records = iter(lines(self.path.read_text("utf8")))
            if next(records, None) != {"run": self.run}:
                raise ValueError("Checkpoint belongs to a different run")
            for row in records:
                key = row["key"]
                if row["model"] != model or key in self.rows or not isinstance(key, str):
                    raise ValueError("Unexpected model or duplicate checkpoint entry")
                counters(row)
                if "rejected" in row:
                    fields = {"key", "model", "elapsed_ms", "usage", "tool_calls", "rejected"}
                    if row["rejected"] is not True or set(row) != fields or row["tool_calls"] != 0:
                        raise ValueError("Invalid rejection receipt")
                    self.rejected.append(row)
                    continue
                text(row["text"], "cached response")
                self.rows[key] = row
        else:
            with self.path.open("x", encoding="utf8", newline="\n") as f:
                f.write(compact({"run": self.run}) + "\n")

    def read(self, client, label, messages, parse):
        # Different repeats and reversed reviews get separate requests even if
        # both texts happen to be identical. Identical twin probes share one.
        key = fingerprint([self.run, label, messages])
        self.used.add(key)
        if key in self.rows:
            self.hits += 1
            row = self.rows[key]
            return parse(row["text"]), row
        return self._record(key, client.ask(messages), parse)

    def _append(self, row):
        with self.path.open("a", encoding="utf8", newline="\n") as f:
            f.write(compact(row) + "\n")

    def _record(self, key, row, parse):
        row = {**row, "key": key}
        try:
            value = parse(row["text"])
        except ValueError:
            # A verified completion still cost tokens. Do not correct its JSON,
            # save the rejected text, or silently resample it.
            receipt = {k: row[k] for k in ("model", "key", "usage", "elapsed_ms", "tool_calls")}
            receipt["rejected"] = True
            self._append(receipt)
            self.rejected.append(receipt)
            print("Rejected response. Cost recorded. Resume explicitly.", file=sys.stderr, flush=True)
            raise
        self._append(row)
        self.rows[key] = row
        print(f"Recorded {len(self.rows)}", file=sys.stderr, flush=True)
        return value, row

    def counts(self):
        if set(self.rows) != self.used or any(r["key"] not in self.used for r in self.rejected):
            raise ValueError("Checkpoint contains requests outside this run")
        totals = measured([*self.rows.values(), *self.rejected])
        if self.rejected:
            totals["rejected"] = {**measured(self.rejected), "receipts": self.rejected}
        return totals
