"""Sample data for `server.py --demo`. Nothing here is real and nothing is scanned."""
import random, threading, time
import netscan as ns

R = random.Random(7)
DEV = [  # type, name, vendor, ip end, ms, extra
    ("router", "Main router", "Huawei Technologies", 1, 2, {"gateway": True, "why": "Your PC sends all internet traffic through it", "ports": [[53, "DNS"], [80, "Web page"]]}),
    ("repeater", "Upstairs repeater", "TP-Link Technologies", 20, 5, {"why": "It broadcasts your Wi-Fi name but is not your main router", "ports": [[80, "Web page"]]}),
    ("laptop", "My laptop", "Intel Corporate", 7, 1, {"self": "laptop", "why": "This is the PC running Home NOC"}),
    ("phone", "Galaxy A55", "", 11, 24, {"private_mac": True, "why": "Its name or maker is a phone"}),
    ("phone", "iPhone", "", 12, 38, {"private_mac": True, "why": "The iPhone and iPad sync port is open", "ports": [[62078, "iPhone or iPad sync"]]}),
    ("tv", "Lounge TV", "Hisense", 15, 9, {"why": "It offers Android TV remote control", "ports": [[8008, "Google Cast"]]}),
    ("camera", "Gate camera", "Hangzhou Hikvision", 30, 6, {"why": "Its name or maker is a camera", "ports": [[554, "Camera video"], [80, "Web page"]]}),
    ("printer", "Office printer", "HP Inc.", 31, 7, {"why": "It offers printing", "ports": [[9100, "Printing"]]}),
    ("desktop", "DESKTOP-4KQ", "Micro-Star International", 40, 3, {"why": "Windows sharing ports are open", "ports": [[445, "File sharing"]]}),
    ("tablet", "Kids tablet", "", 41, 31, {"private_mac": True, "via": 1, "why": "Its name is a tablet"}),
    ("console", "PlayStation 5", "Sony Interactive Entertainment", 42, 12, {"via": 1, "why": "Its name or maker is a game console"}),
    ("smart", "Smart plug", "Espressif Inc.", 43, 44, {"via": 1, "why": "Its maker builds smart home parts", "ports": [[6668, "Tuya smart device"]]}),
]
MS = {"Mumbai": 58, "UAE": 41, "Singapore": 104, "Tokyo": 171, "Seoul": 163, "Sydney": 232, "Frankfurt": 128, "London": 137, "Virginia": 219, "California": 268, "São Paulo": 334, "Cape Town": 198}


def mac(i):
    return ("da" if DEV[i][5].get("private_mac") else "50") + ":c7:bf:%02x:%02x:%02x" % (i * 7 + 16, i * 13 + 5, i * 31 % 255)


def device(i, first, new=False):
    t, name, vendor, end, ms, x = DEV[i]
    d = {"key": mac(i), "ip": f"192.168.10.{end}", "mac": mac(i), "ms": ms, "online": True, "seen": time.time(), "first": first, "vendor": vendor, "private_mac": False, "brand": ns.brand(vendor), "gateway": False,
         "self": "", "trusted": not new, "checked": True, "type": t, "sure": 90, "name": name, "ports": [], "services": [], "title": "", "model": "", **x}
    if "via" in x:
        d["via"] = mac(x["via"])
    return d


def edited(S, key, m):
    S["devices"] = [dict(d, name=m.get("name") or d["name"], type=m.get("type") or d["type"], trusted=m.get("trusted", d["trusted"])) if d["key"] == key else d for d in S["devices"]]


def game_sites(game):
    """Invented servers for the sample. Nothing is contacted."""
    import games
    if game == "cs2":
        return [{"name": n, "place": p} for n, p in (("Mumbai", "India"), ("Chennai", "India"), ("Dubai", "United Arab Emirates"), ("Singapore", "Singapore"), ("Hong Kong", "Hong Kong"), ("Vienna", "Austria"), ("Frankfurt", "Germany"), ("Stockholm", "Sweden"))]
    return games.sites(game)


def game_ping(site):
    if site["name"] == "Bahrain":
        return None
    base = {**MS, "Dubai": 41, "Middle East": 49, "Hong Kong": 122, "Chennai": 71, "Vienna": 121, "Paris": 134, "Stockholm": 141, "Madrid": 146, "Oregon": 281, "Asia": 171, "Europe": 128, "Oceania": 232, "US East": 219, "US Central": 246, "US West": 281, "Brazil": 334}.get(site["name"], 150)
    return None if R.random() < .012 else max(1, round(base + R.gauss(0, 3) + (R.uniform(20, 45) if R.random() < .05 else 0)))


def speed_test(put, S):
    for phase, top in (("download", 46.0), ("upload", 18.5)):
        for i in range(20):
            v = round(top * (1 - 2.7 ** (-i / 4)) * R.uniform(.92, 1.04), 1)
            put("speed", {"status": "running", "phase": phase, "down": v if phase == "download" else 46.2, "up": v if phase == "upload" else None})
            time.sleep(.2)
    put("speed", {"status": "done", "down": 46.2, "up": 18.4, "t": time.time()})
    put("speed_log", S["speed_log"] + [[time.time(), 46.2, 18.4]])


HOPS = [("192.168.10.1", 2, "Your router", ""), ("100.64.0.1", 9, "Provider network", ""), ("203.0.113.9", 14, "", "core1.khi.example.net"), ("", None, "", ""), ("198.51.100.4", 37, "", "edge.dxb.example.net"), ("192.0.2.77", 41, "", ""), ("192.0.2.80", 43, "Destination", "")]


OWNERS = [{}] + [{"org": "Sample Broadband", "cc": "PK", "likely": i in (0, 2)} for i in range(4)] + [{"org": "Google", "cc": "US"}] * 2
DEST = {"ip": "192.0.2.80", "org": "Google", "cc": "US"}


def trace(put, S):
    for n, (ip, ms, w, nm) in enumerate(HOPS, 1):
        time.sleep(.5)
        put("trace", {**S["trace"], "hops": S["trace"]["hops"] + [{"n": n, "ip": ip, "ms": ms, "where": w, "name": nm}]})
    put("trace", {**S["trace"], "status": "done", "t": time.time(), "dest": DEST, "hops": [{**h, **o} for h, o in zip(S["trace"]["hops"], OWNERS)]})


def insights(app, now):
    saved, put = app.saved, app.put
    saved["settings"].update(provider="Sample Broadband", account="0000-SAMPLE", plan_down="50", auto=3)
    for i in range(48):
        saved["days"][time.strftime("%Y-%m-%d", time.localtime(now - i * 86400))] = {"w": 0 if i in (9, 23) else R.randint(900, 1430)}
    out = [{"s": now - 404 * 60, "e": now - 380 * 60, "a": 9, "n": 9}]
    for ago, mins in ((2.3, 6), (4.1, 47), (7.6, 12), (11.2, 135), (15.4, 4), (16.1, 22), (21.8, 9), (26.3, 61), (33, 18), (41, 75)):
        out.append({"s": now - ago * 86400, "e": now - ago * 86400 + mins * 60 + 13, "a": 9, "n": 9})
    out.append({"s": now - 5.5 * 86400, "e": now - 5.5 * 86400 + 400, "a": 0, "n": 9})
    saved["outages"] = sorted(out, key=lambda o: o["s"])
    for i in range(46 * 8, 0, -1):
        t = now - i * 10800 - (i // 8 % 3) * 3600
        h = time.localtime(t).tm_hour
        v = 46 * (.42 if 20 <= h <= 22 else .6 if h in (18, 19, 23) else .82 if h in (16, 17, 0) else 1) * R.uniform(.85, 1.06)
        saved["speed"].append([t, round(v, 1), round(18 * R.uniform(.8, 1.05), 1), 1])
    saved["usage"]["house"] = {app.today(now - i * 86400): [R.uniform(7, 24) * 1e9, R.uniform(.8, 3) * 1e9] for i in range(14)}
    saved["usage"]["house"][app.today(now)] = [9.4e9, 1.3e9]
    share = {5: 4.1e9, 10: 2.2e9, 2: 1.1e9, 3: .82e9, 9: .61e9, 4: .38e9, 6: .12e9, 11: 3e6}
    days = {app.today(now - i * 86400): saved["usage"]["house"][app.today(now - i * 86400)] for i in range(13, -1, -1)}
    put("usage", {"source": "router", "house": days, "pc": {k: None for k in days}, "devices": {mac(i): [v * .9, v * .1] for i, v in share.items()}, "rate": [7.2, 1.4],
                  "router": {"ip": "192.168.10.1", "maker": "MikroTik", "model": "", "server": "", "upnp": True}, "link": {"status": "on", "kind": "MikroTik (sample)"}})
    ports = {"192.168.10.1": {80, 443, 7547}, "192.168.10.20": {80}, "192.168.10.30": {23, 80, 554, 8000}}
    found = app.advice.security_check(S_devices(app), [{"outside": 554, "inside": 554, "ip": "192.168.10.30", "proto": "TCP", "note": "IPCAM"}], True, lambda ip, want: ports.get(ip, set()) & set(want))
    put("secure", {"status": "done", "t": now - 1500, "targets": 3, "findings": [{**f, "ok": False} for f in found]})
    app.publish_insights()


def S_devices(app):
    return app.S["devices"]


NETS = [("HomeNet", 82, 4, "2.4"), ("HomeNet", 57, 6, "2.4"), ("Neighbour 1", 64, 1, "2.4"), ("Neighbour 2", 58, 6, "2.4"), ("Neighbour 3", 71, 6, "2.4"), ("Neighbour 4", 33, 11, "2.4"), ("Neighbour 5", 28, 3, "2.4"), ("Neighbour 6", 45, 8, "2.4"),
        ("HomeNet", 78, 44, "5"), ("Neighbour 1", 52, 36, "5"), ("Neighbour 3", 61, 44, "5"), ("Neighbour 7", 35, 52, "5"), ("Neighbour 8", 22, 149, "5")]


def start(app):
    S, put, now = app.S, app.put, time.time()
    S["windows"] = True
    S["devices"] = [device(i, now - 86400 * (i + 3)) for i in range(len(DEV))]
    app.saved["devices"] = {d["key"]: {"trusted": True} for d in S["devices"]}
    S["net"].update(online=True, ms=43, router_ms=2, since=now - 93000)
    S["scan"] = {"status": "done", "range": "192.168.10.0/24", "gateway": "192.168.10.1", "my_ip": "192.168.10.7", "found": len(DEV), "how": "ARP requests", "last": now, "text": f"{len(DEV)} devices answered"}
    S["wifi"] = {"ssid": "HomeNet", "bssid": mac(0), "signal": 82, "channel": "44", "radio": "802.11ac", "rate": "433.3", "aps": [{"bssid": mac(0), "signal": 82, "channel": "44"}, {"bssid": mac(1), "signal": 57, "channel": "6"}], "nets": [{"ssid": s, "signal": g, "channel": c, "band": b} for s, g, c, b in NETS]}
    put("channels", app.advice.channel_advice(S["wifi"]))
    S["programs"] = [{"name": n, "connections": c, "servers": s} for n, c, s in (("chrome", 23, 14), ("WhatsApp", 6, 3), ("OneDrive", 4, 3), ("Spotify", 3, 2), ("svchost", 2, 2))]
    S["security"] = {"firewall": [{"name": n, "on": True} for n in ("Domain", "Private", "Public")], "antivirus": [{"name": "Windows Defender", "on": True}]}
    S["history"] = [[int(now // 60 - i) * 60, None if 380 < i < 404 else round(43 + R.gauss(0, 5) + (40 if 700 < i < 760 else 0))] for i in range(1439, 0, -1)]
    insights(app, now)
    S["speed_log"] = [[now - i * 14400, round(R.uniform(38, 49), 1), round(R.uniform(15, 20), 1)] for i in range(11, 0, -1)]
    S["traffic"]["hist"] = [[max(.1, round(R.gauss(6, 3), 2)), max(.05, round(R.gauss(1.4, .7), 2))] for _ in range(90)]
    S["trace"] = {"status": "done", "t": now, "host": "8.8.8.8", "hops": [{"n": n, "ip": i, "ms": m, "where": w, "name": nm, **OWNERS[n - 1]} for n, (i, m, w, nm) in enumerate(HOPS, 1)], "dest": DEST}
    for n, s in S["services"].items():
        b = R.randint(90, 210)
        s.update(ok=True, status=200, ms=b // 3, total=b, hist=[round(b * R.uniform(.85, 1.3)) for _ in range(24)])
    for n, r in S["regions"].items():
        r.update(ms=MS[n], ok=True, t=now)
    for ago, a in ((5200, ("Office printer went offline", "192.168.10.31", "info", "device")), (3100, ("Office printer is back online", "192.168.10.31", "info", "device")), (900, ("Netflix is not answering", "No answer in 5 seconds", "warn", "service")), (840, ("Netflix is answering again", "Replied in 188 ms", "good", "service"))):
        app.alert(*a)
        S["alerts"][0]["t"] = now - ago

    def loop():
        n = 0
        while True:
            n += 1
            name, region, *_ = app.REGIONS[n % len(app.REGIONS)]
            ms = round(MS[name] * R.uniform(.94, 1.12))
            put("regions", {**S["regions"], name: {**S["regions"][name], "ms": ms, "t": time.time()}})
            app.feed(name, f"dynamodb.{region}.amazonaws.com", "region", {"ok": True, "ip": f"203.0.113.{n % 250}", "dns": 4, "ms": ms, "total": ms * 2 + 6, "status": 200, "text": f"healthy: dynamodb.{region}.amazonaws.com"})
            if n % 2:
                sn, host = app.SERVICES[n // 2 % len(app.SERVICES)]
                s = S["services"][sn]
                t = round(s["hist"][0] * R.uniform(.85, 1.3))
                put("services", {**S["services"], sn: {**s, "total": t, "hist": (s["hist"] + [t])[-24:]}})
                app.feed(sn, host, "service", {"ok": True, "ip": f"198.51.100.{n % 250}", "dns": 5, "ms": s["ms"], "total": t, "status": 200, "text": "OK"})
            down, up = max(.1, round(R.gauss(7, 3), 2)), max(.05, round(R.gauss(1.5, .7), 2))
            put("traffic", {"down": down, "up": up, "hist": (S["traffic"]["hist"] + [[down, up]])[-90:]})
            put("net", {**S["net"], "ms": round(R.gauss(43, 3)), "router_ms": R.choice((1, 2, 2, 3))})
            # A phone leaves the house and comes back, to show how that looks.
            if n % 60 in (16, 20, 40):
                step, S["devices"] = n % 60, [dict(d) for d in S["devices"]]
                phone = next(d for d in S["devices"] if d["name"] == "iPhone")
                phone.update(missing=step == 16, online=step != 20, seen=time.time())
                if step != 16:
                    app.alert("iPhone went offline" if step == 20 else "iPhone is back online", phone["ip"], "info", "device")
            if n == 9:
                x = {**device(3, time.time(), True), "key": "ba:41:0c:22:9e:10", "mac": "ba:41:0c:22:9e:10", "ip": "192.168.10.52", "name": "", "why": "It hides its real hardware address, as phones do", "sure": 60}
                app.saved["devices"][x["key"]] = {}
                put("devices", S["devices"] + [x])
                put("scan", {**S["scan"], "found": len(DEV) + 1, "last": time.time()})
                app.alert("New device: Phone 192.168.10.52", "It hides its real hardware address, as phones do", "warn", "device")
            time.sleep(1.2)
    threading.Thread(target=loop, daemon=True).start()
