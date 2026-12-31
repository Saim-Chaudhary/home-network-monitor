"""Home NOC: a live dashboard for your home network. Python standard library only.
The page is served to this computer only (127.0.0.1). Run with --demo for sample data."""
import concurrent.futures as cf
import csv, ctypes, http.client, io, ipaddress, json, os, re, socket, ssl, subprocess, struct, sys, threading, time, traceback, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import datetime as dt
import random
import advice, games as gm, hops as hp, netscan as ns, report, router as rt

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = "--demo" in sys.argv
PORT = 8771 if DEMO else 8770
WIN = ns.WIN
DATA = os.path.join(HERE, "homenoc_data.json")
LOG = os.path.join(HERE, "homenoc.log")
OFFLINE_AFTER = 14  # seconds without an answer before a device counts as gone
VERSION = 9
REPORTS = os.path.join(HERE, "reports")

# name, AWS region, latitude, longitude
REGIONS = [("Mumbai", "ap-south-1", 19.1, 72.9), ("UAE", "me-central-1", 25.2, 55.3), ("Singapore", "ap-southeast-1", 1.35, 103.8),
           ("Tokyo", "ap-northeast-1", 35.7, 139.7), ("Seoul", "ap-northeast-2", 37.6, 127.0), ("Sydney", "ap-southeast-2", -33.9, 151.2), ("Frankfurt", "eu-central-1", 50.1, 8.7),
           ("London", "eu-west-2", 51.5, -0.1), ("Virginia", "us-east-1", 38.9, -77.4), ("California", "us-west-1", 37.8, -122.4),
           ("São Paulo", "sa-east-1", -23.5, -46.6), ("Cape Town", "af-south-1", -33.9, 18.4)]
SERVICES = [("Google", "www.google.com"), ("YouTube", "www.youtube.com"), ("WhatsApp", "web.whatsapp.com"), ("Instagram", "www.instagram.com"),
            ("Facebook", "www.facebook.com"), ("Netflix", "www.netflix.com"), ("Microsoft", "www.microsoft.com"), ("GitHub", "github.com"),
            ("Wikipedia", "en.wikipedia.org"), ("Cloudflare", "www.cloudflare.com")]

S = {"demo": DEMO, "windows": WIN, "started": time.time(), "net": {"online": None, "since": time.time(), "ms": None, "router_ms": None, "diagnosis": ""},
     "scan": {"status": "starting", "text": "Starting the first scan"}, "devices": [], "alerts": [], "feed": [],
     "regions": {r[0]: {"lat": r[2], "lon": r[3], "ms": None, "ok": None} for r in REGIONS},
     "services": {s[0]: {"host": s[1], "ms": None, "ok": None, "hist": []} for s in SERVICES},
     "wifi": {}, "traffic": {"down": 0, "up": 0, "hist": []}, "programs": [], "security": {},
     "speed": {"status": "idle"}, "speed_log": [], "trace": {"status": "idle", "hops": [], "host": "8.8.8.8"}, "history": [], "errors": {},
     "usage": {"source": "", "house": {}, "pc": {}, "devices": {}, "rate": None, "router": {}, "link": {"status": "off"}}, "hours": {}, "settings": {}, "months": [], "report": None,
     "secure": {"status": "waiting", "findings": []}, "channels": {}, "games": {"list": gm.LIST, "on": {}}}
lock = threading.RLock()
saved = {"devices": {}, "days": {}, "outages": [], "speed": [], "usage": {"house": {}, "pc": {}, "devices": {}}, "ignored": [], "seen_risks": [], "relays": [], "heard": {},
         "settings": {"provider": "", "account": "", "plan_down": "", "auto": 3}}   # what we remember between runs
viewers = 0
scan_now = threading.Event()
_ids = [int(time.time() * 1000)]


def put(key, value):
    with lock:
        S[key] = value


def new_id():
    _ids[0] += 1
    return _ids[0]


def alert(title, detail="", level="info", kind="note"):
    with lock:
        S["alerts"] = [{"id": new_id(), "t": time.time(), "title": title, "detail": detail, "level": level, "kind": kind}] + S["alerts"][:99]


def note_error(where):
    text = traceback.format_exc()
    with lock:
        S["errors"] = {**S["errors"], where: text.strip().splitlines()[-1][:200]}
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 500_000:
            os.remove(LOG)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.ctime()} [{where}]\n{text}\n")
    except OSError:
        pass


boards = {g: gm.Board(g) for g in gm.GAMES}


def play():
    """Ping game servers while the Game ping page is open. Two pages can watch two games."""
    def show(game, what):
        with lock:
            S["games"] = {**S["games"], "on": {**S["games"]["on"], game: what}}
    extra = ()
    if DEMO:
        import demo
        extra = (demo.game_ping, demo.game_sites)
    for b in boards.values():
        b.step(show, *extra)


def forever(fn, every):
    """Run fn again and again. An error is logged and shown, and never stops the loop."""
    def loop():
        while True:
            try:
                fn()
                if fn.__name__ in S["errors"]:
                    with lock:
                        S["errors"] = {k: v for k, v in S["errors"].items() if k != fn.__name__}
            except Exception:
                note_error(fn.__name__)
            time.sleep(every() if callable(every) else every)
    threading.Thread(target=loop, daemon=True, name=fn.__name__).start()


def load():
    try:
        with open(DATA, encoding="utf-8") as f:
            d = json.load(f)
        for k in saved:
            if isinstance(d.get(k), type(saved[k])):
                saved[k] = {**saved[k], **d[k]} if k in ("settings", "usage") else d[k]
        saved["outages"] = [o if isinstance(o, dict) else {"s": o[0], "e": o[1], "a": 0, "n": 0} for o in saved["outages"]]
        saved["speed"] = saved["speed"] or [x[:3] + [0] for x in d.get("speed_log", [])]
        cutoff = time.time() - 86400
        S["alerts"] = d.get("alerts", [])
        S["speed_log"] = [x[:3] for x in saved["speed"][-30:]]
        S["history"] = [h for h in d.get("history", []) if h[0] > cutoff]
    except (OSError, ValueError):
        pass


def save():
    if DEMO:
        return
    with lock:
        text = json.dumps({**saved, "alerts": S["alerts"], "history": S["history"]})
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, DATA)


# ---------- live answers from real servers ----------

def tcp_ms(host, port=443, timeout=3):
    try:
        addr = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)[0][4]
        t = time.perf_counter()
        with socket.create_connection(addr, timeout=timeout):
            return max(1, round((time.perf_counter() - t) * 1000))
    except OSError:
        return None


TLS = ssl.create_default_context()


def ask(host, path="/", secure=True, method="HEAD"):
    """Send one real web request and time every stage of it."""
    r = {"ok": False, "ip": "", "dns": None, "ms": None, "total": None, "status": 0, "text": ""}
    clock = time.perf_counter
    start = clock()
    try:
        addr = socket.getaddrinfo(host, 443 if secure else 80, socket.AF_INET, socket.SOCK_STREAM)[0][4]
        r["ip"], r["dns"] = addr[0], round((clock() - start) * 1000)
        t = clock()
        sock = socket.create_connection(addr, timeout=5)
        r["ms"] = max(1, round((clock() - t) * 1000))  # one round trip = latency
        with (TLS.wrap_socket(sock, server_hostname=host) if secure else sock) as c:
            c.sendall(f"{method} {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: HomeNOC\r\nAccept: */*\r\nConnection: close\r\n\r\n".encode())
            data = c.recv(4096)
            r["total"] = round((clock() - start) * 1000)
            while b"\r\n\r\n" not in data and len(data) < 16000 and (more := c.recv(4096)):
                data += more
        head, _, body = data.partition(b"\r\n\r\n")
        m = re.match(rb"HTTP/[\d.]+ (\d+) ?([^\r\n]*)", head)
        if m:
            r["status"], r["ok"] = int(m[1]), int(m[1]) < 500
            r["text"] = (body.decode("utf-8", "replace").strip() if method == "GET" else "") or http.client.responses.get(r["status"], "")
            r["text"] = r["text"][:70]
    except socket.gaierror:
        r["text"] = "Name lookup failed"
    except (socket.timeout, TimeoutError):
        r["text"] = "No answer in 5 seconds"
    except ssl.SSLError:
        r["text"] = "Secure connection failed"
    except OSError as e:
        r["text"] = (e.strerror or "Connection failed")[:70]
    return r


def feed(name, host, kind, r):
    with lock:
        S["feed"] = [{"id": new_id(), "t": time.time(), "name": name, "host": host, "kind": kind, **r}] + S["feed"][:39]


_turn = {"region": 0, "service": 0}
_bad = {}


def probe_region():
    name, region, lat, lon = REGIONS[_turn["region"] % len(REGIONS)]
    _turn["region"] += 1
    host = f"dynamodb.{region}.amazonaws.com"
    r = ask(host, "/ping", secure=False, method="GET")
    with lock:
        S["regions"] = {**S["regions"], name: {"lat": lat, "lon": lon, "ms": r["ms"], "ok": r["ok"], "t": time.time()}}
    feed(name, host, "region", r)


def probe_service():
    name, host = SERVICES[_turn["service"] % len(SERVICES)]
    _turn["service"] += 1
    r = ask(host)
    with lock:
        old = S["services"][name]
        S["services"] = {**S["services"], name: {"host": host, "ms": r["ms"], "total": r["total"], "ok": r["ok"], "status": r["status"], "hist": (old["hist"] + [r["total"] if r["ok"] else None])[-24:]}}
    feed(name, host, "service", r)
    service_alert(name, r)


def service_alert(name, r):
    if not S["net"]["online"]:
        return
    n = _bad.get(name, 0)
    if r["ok"]:
        if n >= 2:
            alert(f"{name} is answering again", f"Replied in {r['total']} ms", "good", "service")
        _bad[name] = 0
    else:
        _bad[name] = n + 1
        if n + 1 == 2:
            alert(f"{name} is not answering", r["text"], "warn", "service")


# ---------- is the internet working, and if not, why ----------

_net = {"fails": 0, "slow": 0, "gateway": "", "tick": 0, "minute": 0, "samples": [], "last": 0, "first_fail": 0}


def today(t=None):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def router_alive():
    """Does the router answer? Some ignore ping, so ask for its hardware address too."""
    gw = _net["gateway"]
    if not gw:
        return False, None
    ms = ns.ping_ms(gw)
    if ms is None and WIN:
        try:
            return bool(ns.arp_ask(gw, _net["my_ip"])), None
        except (OSError, AttributeError):
            pass
    return ms is not None, ms


def check_internet():
    now, n = time.time(), dict(S["net"])
    if _net["last"] and now - _net["last"] > 60:  # the PC was asleep: that time was not watched
        n.update(online=None, since=now)
        _net.update(fails=0, open=None, samples=[], minute=0)
    ms = tcp_ms("1.1.1.1") or tcp_ms("8.8.8.8")
    now = _net["last"] = time.time()
    if not ms and not _net["fails"]:
        _net["first_fail"] = now
    _net["fails"] = 0 if ms else _net["fails"] + 1
    _net["tick"] += 1
    n["ms"] = ms
    alive = True
    if _net["gateway"] and (_net["tick"] % 3 == 1 or not ms):
        alive, n["router_ms"] = router_alive()
    elif not _net["gateway"]:
        alive = False
    was = n["online"]
    if ms or _net["fails"] >= 2:
        n["online"] = bool(ms)
        gap = _net.get("open")
        if not ms:
            n["diagnosis"] = ("Your router answers, so the fault is after it: the modem, the cable or your internet provider." if alive else
                              "Your router does not answer. Check its power, your Wi-Fi and this PC first." if _net["gateway"] else "This PC has no network connection.")
            if not gap:
                gap = _net["open"] = {"s": _net["first_fail"], "e": now, "a": 0, "n": 0}
                with lock:
                    saved["outages"] = saved["outages"][-1999:] + [gap]
                n["since"] = gap["s"]
                alert("Internet is down", n["diagnosis"], "bad", "internet")
            gap["e"], gap["a"], gap["n"] = now, gap["a"] + bool(alive), gap["n"] + 1
        else:
            n["diagnosis"] = ""
            if gap:
                gap["e"], _net["open"], n["since"] = now, None, now
                gone = round(now - gap["s"])
                alert("Internet is back", f"It was down for {gone // 60} min {gone % 60} s", "good", "internet")
            elif was is None:
                n["since"] = now
    put("net", n)
    if ms:
        _net["slow"] = _net["slow"] + 1 if ms > 400 else 0
        if _net["slow"] == 5:
            alert("Internet is slow to respond", f"Replies take about {ms} ms. Under 100 ms is normal.", "warn", "internet")
    _net["samples"].append(ms)
    minute = int(now // 60)
    if minute != _net["minute"]:
        if _net["minute"]:
            ok = [x for x in _net["samples"] if x]
            put("history", (S["history"] + [[_net["minute"] * 60, round(sum(ok) / len(ok)) if ok else None]])[-1440:])
            with lock:
                day = saved["days"].setdefault(today(), {"w": 0})
                day["w"] += 1  # minutes watched
        _net["minute"], _net["samples"] = minute, []


# ---------- devices ----------

_live = {}      # key -> device as seen in this run
_details = {}   # key -> what it told us about itself
_looked = {}    # key -> when we last asked
_real = {}      # ip -> (its own hardware address, when seen), for when a repeater answers in its place


def own_kind():
    try:
        class Power(ctypes.Structure):
            _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte), ("x", ctypes.c_ubyte), ("a", ctypes.c_ulong), ("b", ctypes.c_ulong)]
        p = Power()
        ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p))
        return "desktop" if p.flag & 128 else "laptop"
    except Exception:
        return "desktop"


OWN = own_kind()


def look_closer(ips):
    """Ask devices what they are. ips = {ip: key}"""
    src = _net["my_ip"]
    with cf.ThreadPoolExecutor(3) as pool:
        up, md = pool.submit(ns.ssdp, src, set(ips)), pool.submit(ns.mdns, src, set(ips))
        up, md = up.result(), md.result()

    def one(ip):
        ports = [] if ip == src else ns.open_ports(ip)
        title, server = ns.web_title(ip, ports)
        u, m = up.get(ip, {}), md.get(ip, {"services": set(), "names": [], "txt": {}})
        names = [u.get("friendlyName"), m["txt"].get("fn"), *m["names"], ns.netbios_name(ip) if ip != src else socket.gethostname(), ns.reverse_name(ip)]
        old = _details.get(ips[ip], {})
        names = [x.strip() for x in names if x and not re.fullmatch(r"[0-9a-fA-F:-]{12,40}", x.strip())]
        return {"auto_name": names[0][:60] if names else old.get("auto_name", ""), "ports": ports, "title": title, "server": server,
                "model": " ".join(filter(None, (u.get("manufacturer"), u.get("modelName"), u.get("modelDescription"), m["txt"].get("md"), m["txt"].get("model"), m["txt"].get("ty"))))[:120],
                "upnp": u.get("types", ""), "services": sorted(m["services"])}
    with cf.ThreadPoolExecutor(8) as pool:
        for ip, info in zip(ips, pool.map(one, ips)):
            old = _details.get(ips[ip], {})
            # A device that was asleep this time keeps what it told us before.
            _details[ips[ip]] = {k: v or old.get(k, v) for k, v in info.items()}
            _looked[ips[ip]] = time.time()


def describe(key, d):
    """Turn raw facts into what the page shows."""
    mac, memory = d["mac"], saved["devices"].get(key, {})
    info = _details.get(key, {})
    gw = d["ip"] == _net["gateway"]
    aps = S["wifi"].get("aps", [])
    router = next((x["mac"] for x in _live.values() if x["ip"] == _net["gateway"]), "")
    ap = next((a for a in aps if ns.same_box(a["bssid"], mac) and not (router and ns.same_box(a["bssid"], router))), None)
    heard, hidden = saved["heard"].get(mac, {}), mac in saved["relays"] or "|" in key
    if hidden and not gw:
        ap = None
    out = {"key": key, "ip": d["ip"], "mac": mac, "ms": d.get("ms"), "online": not d.get("gone"), "missing": not d.get("gone") and bool(d.get("miss")) and time.time() - d["miss"] > 4, "proxy": bool(d.get("proxy")), "seen": d["seen"], "first": memory.get("first"),
           "vendor": ns.vendor(mac), "brand": "" if hidden and not gw else ns.brand(ns.vendor(mac)), "private_mac": ns.is_private_mac(mac), "gateway": gw, "self": OWN if d["ip"] == _net["my_ip"] else "",
           "ap_match": bool(ap) and not gw, "trusted": bool(memory.get("trusted")), "checked": key in _looked, "hidden": hidden and not gw, "ttl": d.get("ttl"), "os": heard.get("os", ""), "relay": d.get("relay") or (mac if hidden else ""), **{k: info.get(k) for k in ("ports", "title", "server", "model", "upnp", "services")}}
    out["name"] = info.get("auto_name") or heard.get("host", "")
    kind, sure, why = ns.classify(out)
    if memory.get("type"):
        kind, sure, why = memory["type"], 100, "You set this"
    out.update(type=kind, sure=sure, why=why, named=bool(memory.get("name")), name=memory.get("name") or out["name"] or (out["title"] if kind in ("router", "repeater") else "") or "",
               ports=[[p, ns.PORTS.get(p, "")] for p in out["ports"] or []])
    if ap and not gw:
        out["ap"] = ap
    return out


def publish_devices():
    with lock:
        items = [describe(k, d) for k, d in _live.items()]
        # Several addresses behind one hardware address: usually a repeater passing its clients along.
        groups = {}
        for x in items:
            if x["online"] and not x["self"] and x.get("relay"):
                groups.setdefault(x["relay"], []).append(x)
        for x in items:
            if x["gateway"] and x["mac"] in groups:
                groups[x["mac"]].append(x)
        for mac, members in groups.items():
            box = max((m for m in members if m["gateway"] or m["type"] == "repeater"), key=lambda m: m["sure"], default=None)
            if not box:
                box = {"key": "relay|" + mac, "ip": "", "mac": mac, "ms": None, "online": True, "seen": time.time(), "first": None, "vendor": ns.vendor(mac), "type": "repeater", "sure": 75,
                       "why": "Devices reach you through this one hardware address, which is how repeaters work", "name": "", "ports": [], "inferred": True, "trusted": True, "checked": True}
                items.append(box)
            for m in members:
                if m is not box and not box.get("gateway"):
                    m["via"] = box["key"]
        order = {"router": 0, "repeater": 1}
        items.sort(key=lambda x: (not x["online"], order.get(x["type"], 2), tuple(map(int, x["ip"].split("."))) if x["ip"] else ()))
        S["devices"] = items


def label(d):
    kind = {"tv": "TV", "smart": "smart device", "nas": "network storage", "console": "game console", "unknown": "device", "computer": "computer"}.get(d["type"], d["type"])
    return d["name"] or (f"{d['brand']} {kind}" if d.get("brand") else f"{kind[0].upper() + kind[1:]} {d['ip']}")


def sort_out(found, gw, me, now):
    """Decide which device each answering address is. Returns {ip: (key, mac, repeater in between)}.
    A repeater often answers for the devices behind it, so several addresses share its hardware address."""
    by_mac, out = {}, {}
    for i, m in found.items():
        by_mac.setdefault(m, []).append(i)
    for m, ips in by_mac.items():
        if m != found.get(me) and m not in saved["relays"] and len(ips) >= (3 if ns.is_private_mac(m) else 2):
            saved["relays"].append(m)
    heard = {h["ip"]: (m, h["t"]) for m, h in saved["heard"].items() if h.get("ip")}
    for i, m in found.items():
        if i in (gw, me):
            out[i] = (m, m, "")
        elif m in saved["relays"] or len(by_mac[m]) > 1:
            real, t = max(_real.get(i, ("", 0)), heard.get(i, ("", 0)), key=lambda x: x[1])
            if real and now - t < 6 * 3600 and real not in by_mac and real not in saved["relays"]:
                out[i] = (real, real, m)
            else:
                out[i] = (f"{m}|{i}", m, "")
        else:
            _real[i] = (m, now)
            out[i] = (m, m, "")
    return out


def settle(i, key, m, relay, now):
    """One address, one card: retire the card this address had while a repeater was answering for it.
    Returns the old card if one was replaced."""
    swapped = None
    for old, d in list(_live.items()):
        if d["ip"] != i or old == key or not (relay or "|" in key or "|" in old or d["mac"] in saved["relays"]):
            continue
        del _live[old]
        swapped = d
        if (d["mac"] == m or now - d["seen"] < 180) and old in saved["devices"]:
            saved["devices"].setdefault(key, dict(saved["devices"][old]))
    return swapped


def hear_joins():
    """Devices announce their name and system when they join the Wi-Fi."""
    try:
        for data, _ in ns.listen(67):
            S["scan"]["listening"] = True
            try:
                h = ns.parse_dhcp(data) if data else None
            except (IndexError, ValueError):
                h = None
            if not h or not (h["os"] or h["host"]):
                continue
            with lock:
                old = saved["heard"].pop(h["mac"], {})
                for o in saved["heard"].values():
                    if h["ip"] and o.get("ip") == h["ip"]:
                        o["ip"] = ""
                saved["heard"][h["mac"]] = {"t": time.time(), **{k: h[k] or old.get(k, "") for k in ("ip", "host", "os")}}
                while len(saved["heard"]) > 200:
                    del saved["heard"][next(iter(saved["heard"]))]
            scan_now.set()
    except OSError:  # another program is using the port
        S["scan"]["listening"] = False
        time.sleep(600)


def hear_names():
    """Apple, Android and smart devices also say their names now and then."""
    src = _net.get("my_ip")
    if not src:
        return time.sleep(5)
    try:
        for data, ip in ns.listen(5353, "224.0.0.251", src):
            if _net["my_ip"] != src:
                return
            if not data or ip == src or not data[2] & 0x80:
                continue
            key = next((k for k, d in list(_live.items()) if d["ip"] == ip), None)
            if not key or key not in _details:
                continue
            try:
                services, names, txt = ns.parse_mdns(data)
            except (IndexError, ValueError, struct.error):
                continue
            d = _details[key]
            d["services"] = sorted(set(d.get("services") or []) | services)[:30]
            d["model"] = d.get("model") or (txt.get("md") or txt.get("model") or "")[:80]
            names = [n for n in names if n and not re.fullmatch(r"[0-9a-fA-F:-]{12,40}", n)]
            d["auto_name"] = d.get("auto_name") or (names[0][:60] if names else "")
    except OSError:
        time.sleep(600)


def scan():
    me = ns.my_network()
    if not me:
        put("scan", {"status": "problem", "text": "This PC has no network connection, so there is nothing to scan"})
        return
    ip, gw, net = me
    if (gw, ip) != (_net["gateway"], _net.get("my_ip")):
        _live.clear()
    _net["gateway"], _net["my_ip"] = gw, ip
    if not ipaddress.ip_address(ip).is_private:
        put("scan", {"status": "problem", "text": f"This PC is connected straight to the internet ({ip}), not to a home router, so scanning is off"})
        return
    net = ns.scan_range(ip, net)
    base = {"range": str(net), "gateway": gw, "my_ip": ip}
    put("scan", {**S["scan"], **base, "status": "scanning", "text": f"Asking {net.num_addresses - 2} addresses on {net}"})
    found, how = ns.find_devices(ip, net)
    now, first_ever = time.time(), not saved["devices"]
    fresh, keys = [], {}
    with lock:
        for i, (key, m, relay) in sort_out(found, gw, ip, now).items():
            keys[i] = key
            swapped = settle(i, key, m, relay, now)
            was = _live.get(key)
            if key not in saved["devices"]:
                saved["devices"][key] = {"first": now}
                fresh.append(key)
            elif was is None and not swapped and S["scan"].get("last"):
                fresh.append(("back", key))
            # Whether a known device is still here is for `presence` to say. An answer in a scan can be an old one.
            if was is None:
                was = _live[key] = {k: v for k, v in (swapped or {}).items() if k in ("seen", "gone", "miss", "pings", "patience", "ttl")}
            if "seen" not in was or was.get("ip", i) != i:
                was.update(seen=now, gone=False, miss=None)
            was.update(ip=i, mac=m, relay=relay)
    publish_devices()
    with cf.ThreadPoolExecutor(16) as pool:
        here = [d for d in list(_live.values()) if not d.get("ttl") and not d.get("gone")]
        for d, (ms, ttl) in zip(here, pool.map(lambda d: ns.ping(d["ip"]), here)):
            d["ms"], d["ttl"] = ms, ttl or d.get("ttl")
    publish_devices()
    todo = {i: k for i, k in keys.items() if now - _looked.get(k, 0) > 900}
    if todo:
        put("scan", {**S["scan"], "text": f"Found {len(found)}. Asking {len(todo)} of them what they are"})
        look_closer(todo)
        publish_devices()
    by_key = {d["key"]: d for d in S["devices"]}
    if first_ever and found:
        alert(f"First scan found {len(found)} devices", "Open each one and mark the ones you know as trusted", "info", "device")
    elif not first_ever:
        for k in fresh:
            back = isinstance(k, tuple)
            d = by_key.get(k[1] if back else k)
            if d and not d["self"]:
                box = d["type"] in ("router", "repeater") and d["sure"] >= 70
                if back:
                    alert(f"{label(d)} is back online", d["ip"], "info", "device")
                else:
                    alert("New router or repeater on your network" if box else f"New device: {label(d)}", f"{d['ip']}  {d['mac']}  {d['why']}", "bad" if box else "warn", "device")
    alone = len(found) <= (2 if gw in found else 1)
    put("scan", {**S["scan"], **base, "status": "done", "last": time.time(), "how": how, "found": len(found),
                 "text": "Only this PC and the router answered. If you are on guest Wi-Fi, or the router has AP or client isolation on, it hides other devices." if alone else f"{len(found)} devices answered"})


def still_here(d):
    """Is this device on the network this second? Returns (yes or no, ms, ttl)."""
    ms, ttl = ns.ping(d["ip"])
    if ms:
        return True, ms, ttl
    if d["ip"] == _net["gateway"]:  # never disturb the PC's own route to the internet
        return bool(S["net"]["online"]) or bool(ns.arp_ask(d["ip"], _net["my_ip"]) if WIN else False), None, None
    mac = ns.arp_fresh(d["ip"], _net["my_ip"])
    if not mac:
        return False, None, None
    stand_in = mac in saved["relays"] or mac != d["mac"]
    d["proxy"] = stand_in and not d.get("pings")
    # A repeater can answer for a device that has left. Trust that only when the device never answers pings itself.
    return (not stand_in and (ns.arp_fresh.sure or not d.get("pings"))) or (mac in saved["relays"] and not d.get("pings")), None, None


def presence():
    """Check every known device again and again, so leaving and coming back show within seconds."""
    me = _net.get("my_ip")
    with lock:
        for k in [k for k, d in _live.items() if d.get("gone") and time.time() - d["seen"] > 86400]:
            del _live[k]
        here = [(k, d) for k, d in _live.items() if d["ip"] != me]
    if not here:
        return
    with cf.ThreadPoolExecutor(32) as pool:
        got = list(pool.map(lambda x: still_here(x[1]), here))
    now = time.time()
    if not any(alive for alive, _, _ in got):  # this PC lost the network, so nobody can be judged
        for _, d in here:
            d["miss"] = None
        return
    left, back = [], []
    with lock:
        for (k, d), (alive, ms, ttl) in zip(here, got):
            if _live.get(k) is not d:
                continue
            d["ms"] = ms
            if alive:
                if d.get("gone"):
                    back.append(k)
                    if now - d.get("left", 0) < 180:  # it was only asleep, so be more patient with it
                        d["patience"] = min(90, d.get("patience", OFFLINE_AFTER) * 2)
                d.update(seen=now, gone=False, miss=None, tries=0)
                if ms:
                    d.update(pings=True, ttl=ttl or d.get("ttl"), proxy=False)
            elif not d.get("gone"):
                d["miss"], d["tries"] = d.get("miss") or now, d.get("tries", 0) + 1
                if d["tries"] >= 3 and now - d["miss"] >= d.get("patience", OFFLINE_AFTER):
                    d.update(gone=True, left=now)
                    left.append(k)
        for d in _live.values():
            if d["ip"] == me:
                d["seen"] = now
    publish_devices()
    by_key = {d["key"]: d for d in S["devices"]}
    for keys, what in ((left, "went offline"), (back, "is back online")):
        for k in keys:
            if k in by_key:
                alert(f"{label(by_key[k])} {what}", by_key[k]["ip"], "info", "device")


def scan_loop():
    scan()
    scan_now.wait(8 if viewers else 45)
    scan_now.clear()


def check_wifi():
    put("wifi", ns.wifi())


# ---------- this PC ----------

_t = {"last": None}


def read_bytes():
    if WIN:
        for line in ns.run(["netstat", "-e"]).splitlines():
            n = re.findall(r"\d+", line)
            if len(n) == 2:  # first numeric row: bytes received, bytes sent
                return int(n[0]), int(n[1])
        return None
    with open("/proc/net/dev") as f:
        rows = [l.split(":")[1].split() for l in f if ":" in l and not l.strip().startswith("lo:")]
    return sum(int(r[0]) for r in rows), sum(int(r[8]) for r in rows)


def check_traffic():
    b, now = read_bytes(), time.time()
    if b and _t["last"]:
        (d0, u0), t0 = _t["last"]
        dd, du = b[0] - d0, b[1] - u0
        if dd >= 0 and du >= 0:  # counters can restart at zero
            count_use(saved["usage"]["pc"], dd, du)
            down, up = (round(x * 8 / (now - t0) / 1e6, 2) for x in (dd, du))
            put("traffic", {"down": down, "up": up, "hist": (S["traffic"]["hist"] + [[down, up]])[-90:]})
    _t["last"] = (b, now) if b else None


def parse_programs(netstat, tasklist):
    names = {r[1]: r[0] for r in csv.reader(io.StringIO(tasklist)) if len(r) > 1}
    found = {}
    for line in netstat.splitlines():
        p = line.split()
        # An established connection has a real remote port, in every Windows language.
        if len(p) == 5 and p[0] == "TCP" and not p[2].startswith(("127.", "[::1]", "0.0.0.0", "[::]")) and p[4] != "0":
            e = found.setdefault(re.sub(r"\.exe$", "", names.get(p[4], "PID " + p[4]), flags=re.I), [0, set()])
            e[0] += 1
            e[1].add(p[2].rsplit(":", 1)[0])
    return [{"name": n, "connections": c, "servers": len(h)} for n, (c, h) in sorted(found.items(), key=lambda x: -x[1][0])][:12]


def check_programs():
    if WIN:
        put("programs", parse_programs(ns.run(["netstat", "-ano"]), ns.run(["tasklist", "/fo", "csv", "/nh"])))


def powershell(cmd):
    out = ns.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd + " | ConvertTo-Json -Compress"], 40)
    try:
        d = json.loads(out)
    except ValueError:
        return []
    return d if isinstance(d, list) else [d]


def check_security():
    if not WIN:
        return
    fw = powershell("Get-NetFirewallProfile | Select-Object Name,@{n='On';e={[bool]($_.Enabled -eq 'True')}}")
    av = powershell("Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct | Select-Object displayName,productState")
    new = {"firewall": [{"name": x.get("Name"), "on": bool(x.get("On"))} for x in fw],
           "antivirus": [{"name": x.get("displayName"), "on": (int(x.get("productState") or 0) & 0xF000) == 0x1000} for x in av]}
    old = {f["name"]: f["on"] for f in S["security"].get("firewall", [])}
    for f in new["firewall"]:
        if not f["on"] and old.get(f["name"]) is not False:
            alert(f"Windows firewall is off ({f['name']})", "Turn it on in Windows Security", "bad", "security")
    if new["antivirus"] and not any(a["on"] for a in new["antivirus"]) and S["security"].get("av_warned") is None:
        alert("No antivirus is active", "Check Windows Security", "bad", "security")
        new["av_warned"] = True
    put("security", new)


# ---------- tools ----------

def speed_test(auto=False):
    host, head = "speed.cloudflare.com", {"User-Agent": "Mozilla/5.0 HomeNOC"}
    last = saved["speed"][-1][1] if saved["speed"] else 20
    want = int(min(25e6, max(5e6, last * 375_000))) if auto else 50_000_000  # about 3 seconds of data when automatic
    try:
        def rate(n, t):
            return round(n * 8 / max(time.perf_counter() - t, .001) / 1e6, 1)
        c = http.client.HTTPSConnection(host, timeout=20)
        c.request("GET", f"/__down?bytes={want}", headers=head)
        r = c.getresponse()
        if r.status != 200:
            raise OSError(f"The test server answered {r.status}")
        start = t = time.perf_counter()
        n, shown, warm = 0, 0, False
        while time.perf_counter() - start < 8 and (b := r.read(32768)):
            n += len(b)
            if not warm and time.perf_counter() - start > .5:  # connections speed up at first, so leave that part out
                warm, t, n = True, time.perf_counter(), 0
            if time.perf_counter() - shown > .25 and n:
                shown = time.perf_counter()
                put("speed", {"status": "running", "phase": "download", "down": rate(n, t), "auto": auto})
        down = rate(n, t) if n > 200_000 else rate(want, start)
        c.close()
        size = 1_500_000 if down < 15 else 3_000_000 if auto else 8_000_000
        c = http.client.HTTPSConnection(host, timeout=60)
        c.putrequest("POST", "/__up")
        for k, v in {**head, "Content-Length": str(size)}.items():
            c.putheader(k, v)
        c.endheaders()
        t, n = time.perf_counter(), 0
        while n < size:
            c.send(bytes(min(32768, size - n)))
            n += min(32768, size - n)
            if time.perf_counter() - shown > .25:
                shown = time.perf_counter()
                put("speed", {"status": "running", "phase": "upload", "down": down, "up": rate(n, t), "auto": auto})
        c.getresponse().read()
        up = rate(size, t)
        put("speed", {"status": "done", "down": down, "up": up, "t": time.time()})
        with lock:
            saved["speed"] = saved["speed"][-7999:] + [[time.time(), down, up, int(auto)]]
        put("speed_log", [x[:3] for x in saved["speed"][-30:]])
        publish_insights()
        save()
    except (OSError, http.client.HTTPException) as e:
        put("speed", {"status": "failed", "text": str(e)[:120] or "Connection failed"})


_auto = {"slot": None, "minute": random.randint(4, 40)}


def auto_speed():
    """Every N hours. The hour shifts by one each day, so in time every hour of the day gets measured."""
    every, now = int(saved["settings"].get("auto") or 0), time.localtime(time.time())
    slot = (now.tm_yday, now.tm_hour)
    if not every or _auto["slot"] == slot or now.tm_hour % every != now.tm_yday % every or now.tm_min < _auto["minute"] or not S["net"]["online"]:
        return
    usual = saved["speed"][-1][1] if saved["speed"] else 20
    if S["traffic"]["down"] > usual * .2 and now.tm_min < 55:
        return  # this PC is busy downloading, which would spoil the result: try again in a minute
    _auto["slot"] = slot
    start_job("speed", lambda: speed_test(True))


# ---------- data use ----------

_use = {"last": None, "igd": None, "looked": 0, "link": None, "dev_last": {}, "dev_t": 0}


def count_use(box, down, up):
    with lock:
        d = box.setdefault(today(), [0, 0])
        d[0] += down
        d[1] += up
        if len(box) > 62:
            del box[min(box)]


def check_usage():
    now, u = time.time(), dict(S["usage"])
    gw = _net["gateway"]
    if gw and not _use["igd"] and now - _use["looked"] > 600:
        _use["looked"], _use["igd"] = now, rt.find_igd(_net["my_ip"], gw)
    igd = _use["igd"]
    d = next((x for x in S["devices"] if x.get("gateway")), {})
    u["router"] = {"ip": gw, "maker": (igd or {}).get("maker") or d.get("vendor", ""), "model": (igd or {}).get("model") or d.get("model") or d.get("title") or "", "server": d.get("server") or "", "upnp": bool(igd)}
    got = rt.totals(igd) if igd else None
    if got:
        u["source"] = "router"
        if _use["last"] and now - _use["last"][1] < 600:
            (d0, u0), t0 = _use["last"]
            dd, du = rt.grew(d0, got[0]), rt.grew(u0, got[1])
            count_use(saved["usage"]["house"], dd, du)
            u["rate"] = [round(x * 8 / max(now - t0, 1) / 1e6, 2) for x in (dd, du)]
        _use["last"] = (got, now)
    elif igd and _use["last"] and now - _use["last"][1] > 120:
        _use["igd"], u["rate"] = None, None
    link = _use["link"]
    if link and now - _use["dev_t"] > 20:
        try:
            for mac, new in link.read().items():
                old = _use["dev_last"].get(mac)
                if old and now - _use["dev_t"] < 600:
                    count_use(saved["usage"]["devices"].setdefault(mac, {}), rt.grew(old[0], new[0]), rt.grew(old[1], new[1]))
                _use["dev_last"][mac] = new
            _use["dev_t"] = now
            u["link"] = {"status": "on", "kind": link.title}
        except rt.LoginError:
            _use["link"], u["link"] = None, {"status": "failed", "text": "The router no longer accepts the login. Enter it again."}
        except (OSError, ValueError, KeyError, http.client.HTTPException) as e:
            _use["dev_t"], u["link"] = now, {"status": "failed", "kind": link.title, "text": str(e)[:160] or "The router did not answer"}
    days = [today(now - i * 86400) for i in range(13, -1, -1)]
    with lock:
        s = saved["usage"]
        u.update(house={k: s["house"].get(k) for k in days}, pc={k: s["pc"].get(k) for k in days}, devices={m: v.get(days[-1], [0, 0]) for m, v in s["devices"].items() if days[-1] in v})
    put("usage", u)


def connect_router(kind, user, password):
    """The password stays in memory only. It is never written to disk."""
    def job():
        try:
            _use["link"] = rt.connect(_net["gateway"], kind, user, password)
            _use.update(dev_t=0, dev_last={})
            put("usage", {**S["usage"], "link": {"status": "on", "kind": _use["link"].title}})
        except rt.LoginError:
            put("usage", {**S["usage"], "link": {"status": "failed", "text": "The router did not accept that user name or password."}})
        except OSError as e:
            put("usage", {**S["usage"], "link": {"status": "failed", "unsupported": True, "text": str(e)[:200]}})
    put("usage", {**S["usage"], "link": {"status": "trying"}})
    threading.Thread(target=job, daemon=True).start()


# ---------- security check and Wi-Fi advice ----------

def check_ports():
    for _ in range(60):  # wait for the first scan
        if S["scan"].get("last"):
            break
        time.sleep(2)
    put("secure", {**S["secure"], "status": "running"})
    igd = _use["igd"] or (rt.find_igd(_net["my_ip"], _net["gateway"]) if _net["gateway"] else None)
    found = advice.security_check(S["devices"], rt.opened_ports(igd) if igd else [], bool(igd))
    known = {f["id"] for f in S["secure"]["findings"]} | set(saved["seen_risks"])
    for f in found:
        if f["level"] == advice.HIGH and f["id"] not in known and f["id"] not in saved["ignored"]:
            alert(f["title"], f"{next((label(d) for d in S['devices'] if d['ip'] == f['ip']), f['ip'])}. {f['fix']}", "bad", "security")
    saved["seen_risks"] = [f["id"] for f in found]
    targets = sum(d["online"] and d["type"] in ("router", "repeater", "camera") and bool(d["ip"]) for d in S["devices"])
    put("secure", {"status": "done", "t": time.time(), "targets": targets, "findings": [{**f, "ok": f["id"] in saved["ignored"]} for f in found]})


def security_loop():
    check_ports()
    check_now.wait(86400)
    check_now.clear()


check_now = threading.Event()
_air = {"t": 0}


def check_channels():
    if WIN and time.time() - _air["t"] > 300:
        _air["t"] = time.time()
        if advice.refresh_wifi():
            time.sleep(4)
            check_wifi()
    put("channels", advice.channel_advice(S["wifi"]))


# ---------- provider report ----------

def publish_insights():
    cutoff = time.time() - 30 * 86400
    with lock:
        S["hours"] = report.by_hour([x for x in saved["speed"] if x[0] > cutoff])
        S["settings"] = dict(saved["settings"])
        S["months"] = sorted({k[:7] for k in saved["days"]}, reverse=True)[:24]
        f = report.figures(today()[:7], saved["days"], saved["outages"], saved["speed"])
        S["report"] = {"month": today()[:7], "watched": f["watched"], "count": len(f["outages"]), "down": round(f["down"]), "up_pct": f["up_pct"], "avg_down": f["avg_down"], "avg_up": f["avg_up"], "tests": len(f["tests"])}


def report_pdf(month):
    with lock:
        return report.make(month, saved["days"], saved["outages"], saved["speed"], saved["settings"])


def monthly():
    """On the first run in a new month, save last month's report by itself."""
    publish_insights()
    last = (dt.date.today().replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
    path = os.path.join(REPORTS, f"Internet report {last}.pdf")
    if any(k.startswith(last) for k in saved["days"]) and not os.path.exists(path):
        os.makedirs(REPORTS, exist_ok=True)
        with open(path, "wb") as f:
            f.write(report_pdf(last))
        alert("Last month's internet report is ready", f"Saved as reports\\Internet report {last}.pdf", "good", "report")


def save_settings(b):
    with lock:
        s = saved["settings"]
        for k in ("provider", "account"):
            if k in b:
                s[k] = str(b[k]).strip()[:60]
        if "plan_down" in b:
            try:
                v = float(b["plan_down"] or 0)
                s["plan_down"] = f"{v:g}" if 0 < v <= 100000 else ""
            except (TypeError, ValueError):
                pass
        if b.get("auto") in (0, 1, 3, 6):
            s["auto"] = b["auto"]
    publish_insights()
    save()


def parse_hop(line, dest="8.8.8.8"):
    m = re.match(r"\s*(\d+)\s+(.*)", line)
    if not m:
        return None
    ip = re.search(ns.IPV4, m[2])
    times = [float(x) for x in re.findall(r"<?(\d+(?:\.\d+)?)\s*ms", m[2])]
    if not ip and "*" not in m[2]:
        return None
    a = ip and ipaddress.ip_address(ip[0])
    n = int(m[1])
    where = "" if not a else "Your router" if ip[0] == _net["gateway"] else "Destination" if ip[0] == dest else \
        "Provider network" if a in ipaddress.ip_network("100.64.0.0/10") else "Second router, or your provider" if a.is_private and n == 2 else "Private network" if a.is_private else ""
    return {"n": n, "ip": ip[0] if ip else "", "ms": round(min(times)) if times else None, "where": where}


def trace():
    host = S["trace"]["host"]
    try:
        dest = socket.getaddrinfo(host, 443, socket.AF_INET)[0][4][0]
    except OSError:
        put("trace", {"status": "failed", "hops": [], "host": host, "text": f"could not find {host}"})
        return
    args = ["tracert", "-d", "-4", "-h", "24", "-w", "800", dest] if WIN else ["traceroute", "-n", "-m", "24", "-q", "1", dest]
    try:
        p = subprocess.Popen(args, stdout=subprocess.PIPE, text=True, errors="replace", creationflags=0x08000000 if WIN else 0)
        for line in p.stdout:
            hop = parse_hop(line, dest)
            if hop:
                put("trace", {**S["trace"], "status": "running", "hops": S["trace"]["hops"] + [hop]})
        p.wait()
        with cf.ThreadPoolExecutor(12) as pool:  # many routers have a name that shows their city or owner
            owners = pool.submit(hp.name_owners, S["trace"]["hops"], dest)
            names = list(pool.map(lambda h: ns.reverse_name(h["ip"]) if h["ip"] else "", S["trace"]["hops"]))
            found, last = owners.result()
        put("trace", {**S["trace"], "status": "done", "t": time.time(), "dest": {"ip": dest, **last}, "hops": [{**h, "name": n[:60]} for h, n in zip(found, names)]})
    except OSError as e:
        put("trace", {"status": "failed", "hops": [], "host": host, "text": str(e)[:120]})


def start_job(key, fn, host=""):
    with lock:
        if S[key].get("status") == "running":
            return
        S[key] = {"status": "running", "hops": [], "host": host or S["trace"]["host"]} if key == "trace" else {"status": "running", "phase": "connecting"}

    def job():
        try:
            fn()
        except Exception:
            note_error(key)
            put(key, {**S[key], "status": "failed", "text": "Something went wrong. See homenoc.log"})
    threading.Thread(target=job, daemon=True).start()


# ---------- the web page ----------

FILES = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"), "/app.js": ("app.js", "text/javascript"), "/art.js": ("art.js", "text/javascript"), "/insights.js": ("insights.js", "text/javascript"),
         "/games.js": ("games.js", "text/javascript"), "/home.js": ("home.js", "text/javascript"), "/geo.js": ("geo.js", "text/javascript"), "/archivo.woff2": ("archivo.woff2", "font/woff2")}
TYPES = {"router", "repeater", "phone", "tablet", "laptop", "desktop", "computer", "tv", "speaker", "printer", "camera", "console", "smart", "nas", "unknown"}


def edit_device(b):
    key = b.get("key")
    if key not in saved["devices"]:
        return False
    with lock:
        m = saved["devices"][key]
        if "name" in b:
            m["name"] = str(b["name"]).strip()[:40]
        if b.get("type") in TYPES or b.get("type") == "":
            m["type"] = b["type"]
        if "trusted" in b:
            m["trusted"] = bool(b["trusted"])
    if DEMO:
        import demo
        demo.edited(S, key, m)
    else:
        publish_devices()
        save()
    return True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def allowed(self):
        # Stops other websites from reaching the dashboard through your browser.
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def reply(self, code, body=b"{}", kind="application/json", save_as=""):
        self.send_response(code)
        self.send_header("Content-Type", kind if kind.startswith(("font", "application/pdf")) else kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        if save_as:
            self.send_header("Content-Disposition", save_as)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.allowed():
            return self.reply(403)
        path = self.path.split("?")[0]
        if path == "/api/stream":
            return self.stream()
        if path == "/api/version":
            return self.reply(200, json.dumps({"version": VERSION}).encode())
        if path == "/api/report.pdf":
            month = self.path.partition("month=")[2]
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
                return self.reply(400)
            return self.reply(200, report_pdf(month), "application/pdf", f'attachment; filename="Internet report {month}.pdf"')
        if path in FILES:
            name, kind = FILES[path]
            with open(os.path.join(HERE, "web", name), "rb") as f:
                return self.reply(200, f.read(), kind)
        self.reply(404)

    def stream(self):
        """Push every change to the page as it happens."""
        global viewers
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with lock:
            viewers += 1
        sent, quiet = {}, 0
        try:
            while True:
                with lock:
                    parts = {k: json.dumps(v) for k, v in S.items()}
                changed = {k: v for k, v in parts.items() if sent.get(k) != v}
                sent = parts
                quiet = 0 if changed else quiet + 1
                if changed:
                    self.wfile.write(("data: {" + ",".join(f'"{k}":{v}' for k, v in changed.items()) + "}\n\n").encode())
                    self.wfile.flush()
                elif quiet % 20 == 0:
                    self.wfile.write(b": still here\n\n")
                    self.wfile.flush()
                time.sleep(.4)
        except OSError:
            pass
        finally:
            with lock:
                viewers -= 1

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        if not self.allowed() or self.headers.get("X-HomeNOC") != "1" or size > 4000:
            return self.reply(403)
        try:
            body = json.loads(self.rfile.read(size) or b"{}")
        except ValueError:
            return self.reply(400)
        if not isinstance(body, dict):
            return self.reply(400)
        if self.path == "/api/speed":
            start_job("speed", demo_or("speed_test", speed_test))
        elif self.path == "/api/trace":
            host = str(body.get("host") or "").strip().lower()
            if host and not re.fullmatch(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?", host):
                return self.reply(400)
            start_job("trace", demo_or("trace", trace), host)
        elif self.path == "/api/games":
            b = boards.get(str(body.get("game")))
            if not b:
                return self.reply(400)
            b.seen = time.time()
        elif self.path == "/api/scan":
            scan_now.set()
        elif self.path == "/api/alerts/clear":
            put("alerts", [])
        elif self.path == "/api/settings":
            save_settings(body)
        elif self.path == "/api/secure":
            if "id" in body:
                with lock:
                    i = str(body["id"])[:200]
                    saved["ignored"] = [x for x in saved["ignored"] if x != i] + ([i] if body.get("ok") else [])
                    S["secure"] = {**S["secure"], "findings": [{**f, "ok": f["id"] in saved["ignored"]} for f in S["secure"]["findings"]]}
                save()
            elif not DEMO:
                check_now.set()
        elif self.path == "/api/router":
            if DEMO:
                return self.reply(200)
            if body.get("off"):
                _use["link"] = None
                put("usage", {**S["usage"], "link": {"status": "off"}})
            else:
                connect_router(str(body.get("kind")), str(body.get("user") or "")[:80], str(body.get("password") or "")[:200])
        elif self.path == "/api/device":
            if not edit_device(body):
                return self.reply(404)
        else:
            return self.reply(404)
        self.reply(200)


class Server(ThreadingHTTPServer):
    allow_reuse_address = not WIN  # on Windows this would let two copies share one port


def demo_or(name, real):
    if DEMO:
        import demo
        return lambda: getattr(demo, name)(put, S)
    return real


def main():
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        try:
            c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=3)
            c.request("GET", "/api/version")
            same = json.loads(c.getresponse().read() or b"{}").get("version") == VERSION
        except (OSError, ValueError, http.client.HTTPException):
            same = False
        if not same:
            print("An older Home NOC is still running. Close its black window, then start this again.")
            return
        print("Home NOC is already running. Opening it.")
        webbrowser.open(f"http://127.0.0.1:{PORT}/")
        return
    forever(play, 1.5)
    if DEMO:
        import demo
        demo.start(sys.modules[__name__])
    else:
        load()
        publish_insights()
        alert("Monitoring started", "Watching your internet, devices and servers", "good", "note")
        forever(presence, lambda: 2 if viewers else 20)
        forever(check_wifi, lambda: 5 if viewers else 30)
        forever(scan_loop, 1)
        forever(hear_joins, 1)
        forever(hear_names, 1)
        forever(check_internet, 3)
        forever(probe_region, lambda: 1.2 if viewers else 15)
        forever(probe_service, lambda: 1 if viewers else 30)
        forever(check_traffic, 1)
        forever(check_programs, lambda: 3 if viewers else 30)
        forever(check_security, lambda: 30 if viewers else 120)
        forever(check_usage, lambda: 5 if viewers else 30)
        forever(check_channels, lambda: 10 if viewers else 60)
        forever(security_loop, 1)
        forever(auto_speed, 30)
        forever(monthly, 300)
        forever(save, 60)
        start_job("trace", trace)
    url = f"http://127.0.0.1:{PORT}/"
    print("Home NOC is running at", url, "\nKeep this window open. Close it to stop.")
    if "--no-browser" not in sys.argv:
        threading.Timer(1, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        save()


if __name__ == "__main__":
    main()
