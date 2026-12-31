"""Security check for cameras and routers, and Wi-Fi channel advice. No passwords are guessed and nothing is changed."""
import concurrent.futures as cf
import ctypes, socket

HIGH, MEDIUM, LOW = 3, 2, 1
TELNET = (HIGH, "Telnet is open", "Telnet sends passwords as plain text, and camera and router malware looks for it first.", "Turn off Telnet in its settings. If there is no such setting, update its firmware.")
BOX = {
    23: TELNET, 2323: TELNET,
    21: (MEDIUM, "FTP is open", "FTP sends passwords and files without encryption.", "Turn off FTP or USB file sharing in the router settings if you do not use it."),
    445: (MEDIUM, "File sharing is open", "Files on a USB drive in the router may be readable by everyone on your Wi-Fi.", "Turn off USB sharing, or set a password for it."),
    1723: (MEDIUM, "Old VPN type is on", "PPTP was broken years ago and does not protect your data.", "Turn off PPTP. Use WireGuard or OpenVPN if you need a VPN."),
    5555: (HIGH, "Android debug is open", "Anyone on your network can control this device without a password.", "Turn off ADB or developer debugging on it."),
    7547: (LOW, "Provider remote control port", "Providers use it to manage routers they supply. It should only answer your provider.", "Normal on a provider's router. If you bought the router yourself, turn off TR-069 or CWMP."),
    22: (LOW, "SSH is open", "SSH is encrypted. It is only a risk with a weak password.", "Turn it off if you never use it."),
}
VIDEO = (MEDIUM, "Video stream is reachable", "Every device on your network can ask this camera for video.", "Set a strong camera password and turn on RTSP authentication.")
CONTROL = (MEDIUM, "Camera control port is open", "This maker's control port has had serious flaws in old firmware.", "Update the camera's firmware and change its default password.")
CAMERA = {23: TELNET, 2323: TELNET, 21: (MEDIUM, "FTP is open", "FTP sends passwords and files without encryption.", "Turn off FTP in the camera settings."),
          5555: BOX[5555], 554: VIDEO, 8554: VIDEO, 8000: CONTROL, 34567: CONTROL, 37777: CONTROL}
RISKY_OUTSIDE = {21, 22, 23, 80, 445, 554, 2323, 3389, 5555, 5900, 8000, 8080, 8554, 34567, 37777}


def _open(ip, ports):
    def one(p):
        try:
            with socket.create_connection((ip, p), timeout=1.2):
                return p
        except OSError:
            return None
    with cf.ThreadPoolExecutor(16) as pool:
        return {p for p in pool.map(one, ports) if p}


def security_check(devices, mappings, upnp, look=_open):
    """Returns findings, worst first."""
    out, by_ip = [], {d["ip"]: d for d in devices}

    def add(d, port, rule):
        level, title, why, fix = rule
        out.append({"id": f"{d.get('mac') or d['ip']}|{port}|{title}", "key": d.get("key", ""), "ip": d["ip"], "port": port, "level": level, "title": title, "why": why, "fix": fix})
    for d in devices:
        if not d["online"] or not d["ip"] or d["type"] not in ("router", "repeater", "camera"):
            continue
        rules = CAMERA if d["type"] == "camera" else BOX
        found = look(d["ip"], [*rules, 80, 443])
        for p in sorted(found & set(rules)):
            if not (p == 8554 and 554 in found) and not (p == 2323 and 23 in found):
                add(d, p, rules[p])
        if 80 in found and 443 not in found:
            add(d, 80, (LOW, "Settings page is not encrypted", "Its password travels unprotected when you log in.", "Log in only from your own Wi-Fi, and use a password you use nowhere else."))
    for m in mappings:
        d = by_ip.get(m["ip"], {"ip": m["ip"], "type": "unknown", "key": "", "mac": ""})
        risky = d["type"] == "camera" or m["inside"] in RISKY_OUTSIDE or m["outside"] in RISKY_OUTSIDE
        add(d, m["outside"], (HIGH if risky else LOW, f"Port {m['outside']} is open to the whole internet", "The router lets strangers reach this device" + (f" ({m['note']})." if m["note"] else "."),
                              "Remove this port forward in the router settings and use the maker's app instead." if risky else "Fine for games and calls you started. Otherwise remove it."))
    gw = next((d for d in devices if d.get("gateway")), None)
    if upnp and gw:
        add(gw, 1900, (LOW, "UPnP is on", "Any app or infected device at home can open ports to the internet by itself.", "Turn off UPnP if no game console or app needs it. Data use totals on this page also need it."))
    return sorted(out, key=lambda f: -f["level"])


# ---------- Wi-Fi channels ----------

BLOCKS = [(36, 48), (52, 64), (100, 112), (116, 128), (132, 144), (149, 161)]
NO_RADAR = {(36, 48), (149, 161)}


def _weight(signal):
    return (signal / 100) ** 2


def channel_advice(wifi):
    """Scores each channel by how strongly neighbours use it. Lower is quieter."""
    mine, nets, bands = wifi.get("ssid"), wifi.get("nets") or [], []
    if not mine:
        return {}
    for band in ("2.4", "5"):
        here = [n for n in nets if n["band"] == band]
        own, others = [n for n in here if n["ssid"] == mine], [n for n in here if n["ssid"] != mine]
        if band == "2.4":
            spots = [{"name": str(c), "first": c, "score": sum(_weight(n["signal"]) * max(0, 1 - abs(n["channel"] - c) / 5) for n in others), "count": sum(abs(n["channel"] - c) < 5 for n in others), "easy": True} for c in (1, 6, 11)]
            at = lambda n: sum(_weight(o["signal"]) * max(0, 1 - abs(o["channel"] - n["channel"]) / 5) for o in others)
        else:
            inside = lambda n, b: b[0] <= n["channel"] <= b[1] + 3
            spots = [{"name": f"{b[0]} to {b[1]}", "first": b[0], "score": sum(_weight(n["signal"]) for n in others if inside(n, b)), "count": sum(inside(n, b) for n in others), "easy": b in NO_RADAR} for b in BLOCKS]
            at = lambda n: sum(_weight(o["signal"]) for o in others if any(inside(n, b) and inside(o, b) for b in BLOCKS))
        best = min((s for s in spots if s["easy"]), key=lambda s: s["score"])
        for s in spots:
            s["score"] = round(s["score"], 2)
        item = {"band": band, "own": own, "others": len(others), "spots": spots, "best": best["name"], "move": False, "text": ""}
        if own:
            main = max(own, key=lambda n: n["signal"])
            now = at(main)
            item["now"] = main["channel"]
            same = main["channel"] == best["first"] if band == "2.4" else best["first"] <= main["channel"] <= best["first"] + 12
            if band == "2.4" and main["channel"] not in (1, 6, 11) and now >= best["score"]:
                item.update(move=True, text=f"Channel {main['channel']} overlaps two groups of neighbours. Move to {best['name']}.")
            elif not same and now > best["score"] * 1.3 + .1:
                cut = round((1 - best["score"] / now) * 100)
                item.update(move=True, text=f"Move from channel {main['channel']} to {best['first'] if band == '5' else best['name']}. Neighbour noise drops by about {cut}%.")
            else:
                item["text"] = f"Stay on channel {main['channel']}. No other channel is clearly quieter."
        else:
            item["text"] = f"Your network does not use {band} GHz here." + (" Turning it on gives faster Wi-Fi near the router." if band == "5" else "")
        bands.append(item)
    return {"bands": bands, "heard": len(nets)}


def refresh_wifi():
    """Ask Windows to listen for nearby networks again. Without this its list can be old."""
    try:
        w = ctypes.WinDLL("wlanapi")
        handle, ver, lst = ctypes.c_void_p(), ctypes.c_ulong(), ctypes.c_void_p()
        w.WlanOpenHandle.argtypes = [ctypes.c_ulong, ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p)]
        w.WlanEnumInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        w.WlanScan.argtypes = [ctypes.c_void_p] * 5
        w.WlanFreeMemory.argtypes = [ctypes.c_void_p]
        w.WlanCloseHandle.argtypes = [ctypes.c_void_p] * 2
        if w.WlanOpenHandle(2, None, ctypes.byref(ver), ctypes.byref(handle)):
            return False
        try:
            if w.WlanEnumInterfaces(handle, None, ctypes.byref(lst)):
                return False
            count = ctypes.cast(lst, ctypes.POINTER(ctypes.c_ulong))[0]
            for i in range(min(count, 8)):  # list header is 8 bytes, each entry 532
                w.WlanScan(handle, lst.value + 8 + i * 532, None, None, None)
            w.WlanFreeMemory(lst)
        finally:
            w.WlanCloseHandle(handle, None)
        return True
    except (OSError, AttributeError):
        return False
