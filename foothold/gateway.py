"""Small client for an OpenAI-compatible endpoint. Every reply is cached on disk by the
hash of the full request, so a run can be stopped, resumed and re-scored for free.
It stops the whole run as soon as the account refuses, instead of hammering it."""
import concurrent.futures as cf, hashlib, json, os, pathlib, sys, threading, time, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache"
URL = os.environ.get("FOOTHOLD_URL", "http://127.0.0.1:8000/v1")
API_KEY = os.environ.get("FOOTHOLD_API_KEY", "")
URL_FILE = ROOT / ".url"      # write a new address here while a run is going and it is picked up
AWAY = int(os.environ.get("FOOTHOLD_WAIT", "60"))   # seconds to wait for a server that does not answer
JUDGE = os.environ.get("FOOTHOLD_JUDGE", "gpt-6-luna")
EFFORT = os.environ.get("FOOTHOLD_EFFORT", "low")      # set it to an empty value for models without this setting
WORKERS = int(os.environ.get("FOOTHOLD_WORKERS", "2"))
_stop = threading.Event()
_refusals = [0]
PAUSE = 300   # seconds to wait after the first refusal; a second one ends the run
_lock = threading.Lock()
stats = {"calls": 0, "cached": 0, "input": 0, "output": 0, "errors": 0}


class Refused(RuntimeError):
    pass


def url():
    return (URL_FILE.read_text("utf8").strip() if URL_FILE.exists() else "") or URL


def _wait_for_server():
    """The app was closed or restarted: wait for it instead of failing the whole run."""
    t = time.time(); print(f"no answer from {url()}, waiting up to {AWAY} s (set FOOTHOLD_URL to your server)", file=sys.stderr, flush=True)
    while time.time() - t < AWAY and not _stop.is_set():
        try: urllib.request.urlopen(url().removesuffix("/v1") + "/health", timeout=5); return True
        except urllib.error.HTTPError: return True      # it answers, it just has no /health page
        except Exception: time.sleep(min(10, AWAY))
    return False


def _key(body, salt):
    return hashlib.sha256(json.dumps([body, salt], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def ask(messages, model=None, effort=None, salt="", timeout=170):
    if isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]
    body = {"model": model or JUDGE, "messages": messages, "reasoning_effort": effort or EFFORT}
    if not body["reasoning_effort"]: del body["reasoning_effort"]
    k = _key(body, salt)
    f = CACHE / k[:2] / (k + ".json")
    if f.exists():
        with _lock: stats["cached"] += 1
        return json.loads(f.read_text("utf8"))["text"]
    last = None
    for attempt in range(3):
        if _stop.is_set(): raise Refused("run stopped after a refusal")
        try:
            t = time.time()
            r = urllib.request.Request(url() + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json", **({"Authorization": "Bearer " + API_KEY} if API_KEY else {})})
            d = json.load(urllib.request.urlopen(r, timeout=timeout))
            text = (d["choices"][0]["message"].get("content") or "").strip()
            if not text: raise ValueError("empty reply")
            u = d.get("usage") or {}
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".%d.tmp" % threading.get_ident())
            tmp.write_text(json.dumps({"text": text, "model": d.get("model"), "usage": u, "seconds": round(time.time() - t, 2)}, ensure_ascii=False), "utf8")
            os.replace(tmp, f)
            with _lock:
                stats["calls"] += 1; stats["input"] += u.get("prompt_tokens", 0); stats["output"] += u.get("completion_tokens", 0)
            return text
        except urllib.error.HTTPError as e:
            detail = e.read()[:300].decode("utf8", "ignore")
            if e.code in (401, 403, 429):
                with _lock:
                    first = _refusals[0] == 0 or time.time() - _refusals[0] < 20
                    _refusals[0] = _refusals[0] or time.time()
                if not first or e.code == 401: _stop.set(); raise Refused(f"{e.code} {detail}")
                print("refused once, waiting", PAUSE, "s", flush=True); time.sleep(PAUSE); last = str(e.code); continue
            last = f"{e.code} {detail}"
        except Exception as e:
            last = repr(e)
            if isinstance(e, (urllib.error.URLError, ConnectionError)) and not _wait_for_server(): _stop.set(); raise Refused(f"no answer from {url()}")
        time.sleep(2 + 4 * attempt)
    with _lock: stats["errors"] += 1
    raise RuntimeError(last)


def pmap(fn, items, workers=None, budget=None, label=""):
    """Run fn over items in parallel. Returns [(item, result or None)] and never hides failures."""
    t0, out, fails = time.time(), {}, []
    with cf.ThreadPoolExecutor(workers or WORKERS) as ex:
        def run(i):
            if budget and time.time() - t0 > budget: raise TimeoutError("time budget reached")
            return fn(items[i])
        fut = {ex.submit(run, i): i for i in range(len(items))}
        for f in cf.as_completed(fut):
            try: out[fut[f]] = f.result()
            except Exception as e: fails.append((fut[f], repr(e)[:160]))
    if label:
        why = {}
        for _, e in fails: why[e] = why.get(e, 0) + 1
        print(f"{label}: {len(out)}/{len(items)} done in {time.time()-t0:.0f}s, failures {why or 0}", flush=True)
    return [(items[i], out.get(i)) for i in range(len(items))]


def parse_json(text):
    t = text.strip()
    if "```" in t:
        t = t.split("```")[1]; t = t[4:] if t.lower().startswith("json") else t
    a, b = t.find("{"), t.rfind("}")
    s = t[a:b + 1]
    try: return json.loads(s, strict=False)
    except Exception:
        import re
        return json.loads(re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", s), strict=False)


def ask_json(messages, model=None, effort=None, salt="", check=None):
    """Ask for JSON; if a reply does not parse or fails `check`, ask again under a new cache key (twice at most)."""
    for n in range(3):
        try:
            d = parse_json(ask(messages, model, effort, salt + ("" if n == 0 else f"#again{n}")))
            if check: check(d)
            return d
        except Refused: raise
        except Exception as e: err = e
    raise err
