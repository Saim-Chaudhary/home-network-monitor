"""Live ping to the places where games run their servers.

Two kinds of measurement, always labelled on the page:
- real: the game company's own test or relay machine answers a ping (CS2, Fortnite).
- near: the company does not publish its servers, so a cloud machine in the same city is timed instead.
Nothing is measured unless somebody is looking at the Game ping page.
"""
import concurrent.futures as cf
import json, re, socket, time, urllib.request
import netscan as ns

AWS = {"Mumbai": ("India", "ap-south-1"), "Dubai": ("United Arab Emirates", "me-central-1"), "Bahrain": ("Bahrain", "me-south-1"), "Singapore": ("Singapore", "ap-southeast-1"), "Hong Kong": ("Hong Kong", "ap-east-1"),
       "Tokyo": ("Japan", "ap-northeast-1"), "Seoul": ("South Korea", "ap-northeast-2"), "Sydney": ("Australia", "ap-southeast-2"), "Frankfurt": ("Germany", "eu-central-1"), "London": ("United Kingdom", "eu-west-2"),
       "Paris": ("France", "eu-west-3"), "Stockholm": ("Sweden", "eu-north-1"), "Madrid": ("Spain", "eu-south-2"), "Virginia": ("United States", "us-east-1"), "Oregon": ("United States", "us-west-2"), "São Paulo": ("Brazil", "sa-east-1")}
EPIC = [("Middle East", "me", "Fortnite's Middle East server"), ("Asia", "asia", "Tokyo, Japan"), ("Europe", "eu", "Europe"), ("Oceania", "oce", "Sydney, Australia"), ("US East", "nae", "United States"),
        ("US Central", "nac", "United States"), ("US West", "naw", "United States"), ("Brazil", "br", "São Paulo, Brazil")]
# id: (name, kind, sites, note). A site is (city, what the game calls it).
GAMES = {
    "valorant": ("Valorant", "near", [("Mumbai", ""), ("Bahrain", ""), ("Singapore", ""), ("Hong Kong", ""), ("Tokyo", ""), ("Seoul", ""), ("Sydney", ""), ("Frankfurt", ""), ("London", ""), ("Paris", ""), ("Stockholm", ""), ("Madrid", ""), ("Virginia", ""), ("São Paulo", "")],
                 "Riot does not let outsiders ping its servers, so this times a machine in the same city. Your account's region decides which of these you can play on."),
    "pubgm": ("PUBG Mobile", "near", [("Singapore", "Asia server, likely city"), ("Mumbai", "Asia server, likely city"), ("Dubai", "Middle East server, city uncertain"), ("Frankfurt", "Europe server"), ("Tokyo", "KRJP server"), ("Virginia", "North America server"), ("São Paulo", "South America server")],
              "PUBG Mobile does not publish its cities, so these are the likely ones. The number inside the game can differ."),
    "pubg": ("PUBG PC", "near", [("Seoul", "Asia"), ("Singapore", "Southeast Asia"), ("Frankfurt", "Europe"), ("Virginia", "North America"), ("São Paulo", "South America")],
             "PUBG does not let outsiders ping its servers, so this times a machine in the city each region is reported to use."),
    "cs2": ("Counter-Strike 2", "real", [], "These are Valve's own machines, from the list the game itself downloads. The nearest eight are shown."),
    "fortnite": ("Fortnite", "real", [], "These are the test machines Epic Games runs for each Fortnite region."),
}
LIST = [{"id": k, "name": v[0], "kind": v[1]} for k, v in GAMES.items()]
SDR = "https://api.steampowered.com/ISteamApps/GetSDRConfig/v1/?appid=730"
_valve = {"t": 0, "sites": []}
_found = {}   # host -> its address, so looking up the name never counts as ping


def read_valve(config):
    """Turn Valve's network file into sites. One entry per city."""
    out = {}
    for code, p in (config.get("pops") or {}).items():
        relays = [r.get("ipv4") for r in p.get("relays") or [] if re.fullmatch(ns.IPV4, str(r.get("ipv4")))]
        m = re.match(r"\s*([^(]+?)\s*(?:\(([^)]*)\))?\s*$", str(p.get("desc") or ""))
        if not relays or not m or "perfect world" in p["desc"].lower() or code.startswith("pw"):
            continue  # Perfect World sites are for players inside China
        out.setdefault(m[1], {"name": m[1][:40], "place": (m[2] or m[1])[:40], "ip": relays[0], "how": "ping"})
    return list(out.values())


def valve_sites():
    if time.time() - _valve["t"] > 86400 or not _valve["sites"]:
        with urllib.request.urlopen(urllib.request.Request(SDR, headers={"User-Agent": "HomeNOC"}), timeout=10) as r:
            _valve["sites"] = read_valve(json.loads(r.read(4_000_000)))
        _valve["t"] = time.time()
    with cf.ThreadPoolExecutor(12) as pool:  # try every city once, keep the nearest
        ms = list(pool.map(one, _valve["sites"]))
    near = sorted((m, i) for i, m in enumerate(ms) if m is not None)[:8]
    return [_valve["sites"][i] for _, i in near]


def sites(game):
    if game == "cs2":
        return valve_sites()
    if game == "fortnite":
        return [{"name": n, "place": p, "host": f"ping-{c}.ds.on.epicgames.com", "how": "ping"} for n, c, p in EPIC]
    return [{"name": c, "place": AWS[c][0], "label": label, "host": f"dynamodb.{AWS[c][1]}.amazonaws.com", "how": "connect"} for c, label in GAMES[game][2]]


def one(site):
    """One round trip in milliseconds, or None."""
    try:
        ip = site.get("ip") or _found.get(site["host"])
        if not ip:
            ip = _found[site["host"]] = socket.gethostbyname(site["host"])
        if site["how"] == "ping":
            return ns.ping_ms(ip)
        t = time.perf_counter()
        with socket.create_connection((ip, 443), timeout=1.5):
            return max(1, round((time.perf_counter() - t) * 1000))
    except OSError:
        if site.get("host"):
            _found.pop(site["host"], None)
        return None


def summary(site, hist):
    """What the page shows for one place, from its last 30 tries."""
    good = [x for x in hist if x is not None]
    last = sorted(good[-5:])
    jumps = [abs(a - b) for a, b in zip(good, good[1:])]
    return {"name": site["name"], "place": site["place"], "label": site.get("label", ""), "hist": hist[-30:], "tries": len(hist), "ms": last[len(last) // 2] if last and any(x is not None for x in hist[-4:]) else None,
            "jitter": round(sum(jumps) / len(jumps)) if len(jumps) > 2 else None, "loss": round(100 * (len(hist) - len(good)) / len(hist)) if hist else 0}


class Board:
    """Measures one game while a page shows it."""
    def __init__(self, game):
        self.game, self.seen, self.sites, self.hist = game, 0, [], []

    def step(self, show, measure=one, find=sites):
        if time.time() - self.seen > 25:
            self.sites = []
            return
        name, kind, _, note = GAMES[self.game]
        base = {"game": self.game, "name": name, "kind": kind, "note": note}
        if not self.sites:
            show(self.game, {**base, "status": "finding", "sites": []})
            try:
                self.sites = find(self.game)
            except (OSError, ValueError, AttributeError, TypeError):
                self.sites = []
            self.hist = [[] for _ in self.sites]
            if not self.sites:
                show(self.game, {**base, "status": "failed", "sites": []})
                self.seen = 0  # try again when the page asks next
                return
        with cf.ThreadPoolExecutor(16) as pool:
            got = list(pool.map(measure, self.sites))
        for h, ms in zip(self.hist, got):
            h.append(ms)
            del h[:-30]
        show(self.game, {**base, "status": "live", "sites": [summary(s, h) for s, h in zip(self.sites, self.hist)]})
