"""Finds and identifies devices on the local network. Standard library only.

How a device is found: the PC sends an ARP request to every address on the home
network. ARP is how devices find each other on a LAN, so even phones and PCs
that ignore ping will answer it.
"""
import concurrent.futures as cf
import ctypes, http.client, ipaddress, json, os, platform, re, socket, struct, subprocess, urllib.request
from html import unescape
from urllib.parse import urlsplit

WIN = platform.system() == "Windows"
HERE = os.path.dirname(os.path.abspath(__file__))
IPV4 = r"\d+\.\d+\.\d+\.\d+"


def run(args, timeout=20):
    """Run a system command and return its text output."""
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout,
                              creationflags=0x08000000 if WIN else 0).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------- which network am I on ----------

def parse_routes(text):
    """Read `route print -4`. Returns (my_ip, gateway, network) or None."""
    rows = re.findall(rf"^\s*({IPV4})\s+({IPV4})\s+(.+?)\s+({IPV4})\s+(\d+)\s*$", text, re.M)
    # A VPN or virtual adapter has no gateway address here, so it is skipped.
    defaults = [(int(m), gw.strip(), ip) for d, mask, gw, ip, m in rows
                if d == "0.0.0.0" and mask == "0.0.0.0" and re.fullmatch(IPV4, gw.strip())]
    if not defaults:
        return None
    _, gw, ip = min(defaults)
    for d, mask, _, iface, _ in rows:
        if iface == ip and d != "0.0.0.0" and mask not in ("0.0.0.0", "255.255.255.255"):
            net = ipaddress.ip_network(f"{d}/{mask}", strict=False)
            if ipaddress.ip_address(ip) in net and not net.is_multicast:
                return ip, gw, net
    return ip, gw, ipaddress.ip_network(ip + "/24", strict=False)


def my_network():
    if WIN:
        found = parse_routes(run(["route", "print", "-4"]))
        if found:
            return found
    gw = ""
    try:
        with open("/proc/net/route") as f:
            for line in f.readlines()[1:]:
                p = line.split()
                if p[1] == "00000000":
                    gw = socket.inet_ntoa(struct.pack("<L", int(p[2], 16)))
                    break
    except OSError:
        pass
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))  # sends nothing, only picks the adapter
        ip = s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()
    return ip, gw, ipaddress.ip_network(ip + "/24", strict=False)


def scan_range(ip, net):
    """Never scan more than 1022 addresses."""
    return net if net.prefixlen >= 22 else ipaddress.ip_network(ip + "/24", strict=False)


# ---------- finding devices ----------

def arp_ask(ip, src):
    """Windows: ask one address for its hardware address. None if nobody answers."""
    fn = ctypes.WinDLL("iphlpapi").SendARP
    fn.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    fn.restype = ctypes.c_ulong
    num = lambda a: int.from_bytes(socket.inet_aton(a), "little")
    buf, size = (ctypes.c_ubyte * 8)(), ctypes.c_ulong(6)
    if fn(num(ip), num(src), ctypes.byref(buf), ctypes.byref(size)) == 0 and size.value == 6:
        return ":".join(f"{b:02x}" for b in buf[:6])
    return None


class _Neighbour(ctypes.Structure):  # MIB_IPNET_ROW2
    _fields_ = [("family", ctypes.c_ushort), ("port", ctypes.c_ushort), ("ip", ctypes.c_ubyte * 4), ("rest", ctypes.c_ubyte * 20), ("index", ctypes.c_ulong if WIN else ctypes.c_uint32), ("luid", ctypes.c_ulonglong),
                ("mac", ctypes.c_ubyte * 32), ("size", ctypes.c_uint32), ("state", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("reach", ctypes.c_uint32)]


def arp_fresh(ip, src):
    """Who answers for this address right now? Windows remembers old answers for a while, so a device that left can
    look present. This call throws the old answer away first."""
    if not WIN:
        return parse_arp(run(["ip", "neigh", "show", ip]).replace("lladdr", "at"), ipaddress.ip_network(ip + "/24", strict=False)).get(ip)
    try:
        lib = ctypes.WinDLL("iphlpapi")
        row, index = _Neighbour(), ctypes.c_uint32()
        raw = socket.inet_aton(ip)
        if lib.GetBestInterface(ctypes.c_uint32(int.from_bytes(raw, "little")), ctypes.byref(index)) == 0:
            row.family, row.index = 2, index.value
            row.ip[:] = raw
            code = lib.ResolveIpNetEntry2(ctypes.byref(row), None) & 0xFFFFFFFF
            if code == 0 and row.size == 6:
                return ":".join(f"{b:02x}" for b in row.mac[:6])
            if code in (67, 53, 1231, 121, 1460):  # nobody answered
                return None
    except (OSError, AttributeError):
        pass
    arp_fresh.sure = False  # the older call below may repeat an old answer
    return arp_ask(ip, src)


arp_fresh.sure = True


def parse_arp(text, net):
    found = {}
    for ip, mac in re.findall(rf"({IPV4})\)?\s+(?:at\s+|0x\d+\s+0x[26]\s+)?((?:[0-9a-fA-F]{{1,2}}[:-]){{5}}[0-9a-fA-F]{{1,2}})", text):
        mac = ":".join(p.zfill(2) for p in re.split("[:-]", mac)).lower()
        a = ipaddress.ip_address(ip)
        if a in net and a not in (net.broadcast_address, net.network_address) and not int(mac[:2], 16) & 1 and mac != "00:00:00:00:00:00":
            found[ip] = mac
    return found


def nudge(net, src):
    """Send one empty packet to every address so the PC fills its ARP table."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind((src, 0))
        for h in net.hosts():
            try:
                s.sendto(b"", (str(h), 9))
            except OSError:
                pass
    except OSError:
        pass
    finally:
        s.close()


def find_devices(src, net):
    """Returns ({ip: mac}, method name)."""
    if WIN:
        try:
            hosts = [str(h) for h in net.hosts()]
            with cf.ThreadPoolExecutor(128) as pool:
                got = {h: m for h, m in zip(hosts, pool.map(lambda h: arp_ask(h, src), hosts)) if m and m != "00:00:00:00:00:00"}
            if any(h != src for h in got):
                return got, "ARP requests"
        except (OSError, AttributeError):
            pass
    nudge(net, src)
    import time
    time.sleep(3)
    if WIN:
        text = run(["arp", "-a"])
    else:
        try:
            with open("/proc/net/arp") as f:
                text = f.read()
        except OSError:
            text = run(["arp", "-an"])
    found = parse_arp(text, net)
    import uuid
    found.setdefault(src, ":".join(f"{uuid.getnode():012x}"[i:i + 2] for i in range(0, 12, 2)))  # a PC is not in its own table
    return found, "ARP table"


class _Reply(ctypes.Structure):  # ICMP_ECHO_REPLY
    _fields_ = [("addr", ctypes.c_uint32), ("status", ctypes.c_uint32), ("rtt", ctypes.c_uint32), ("size", ctypes.c_ushort), ("reserved", ctypes.c_ushort), ("data", ctypes.c_void_p), ("ttl", ctypes.c_ubyte)]


def _echo(ip, wait=1500):
    """Ping through Windows itself, without starting a ping program each time."""
    lib = ctypes.WinDLL("iphlpapi")
    lib.IcmpCreateFile.restype = ctypes.c_void_p
    lib.IcmpSendEcho.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_ushort, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
    lib.IcmpCloseHandle.argtypes = [ctypes.c_void_p]
    h = lib.IcmpCreateFile()
    if h in (None, ctypes.c_void_p(-1).value):
        raise OSError("no ping handle")
    try:
        to, buf = int.from_bytes(socket.inet_aton(ip), "little"), ctypes.create_string_buffer(256)
        if not lib.IcmpSendEcho(h, to, b"HomeNOC-HomeNOC-", 16, None, buf, 256, wait):
            return None, None
        r = _Reply.from_buffer(buf)
        return (max(1, r.rtt), r.ttl or None) if r.status == 0 and r.addr == to else (None, None)
    finally:
        lib.IcmpCloseHandle(h)


def ping(ip):
    """Returns (milliseconds, TTL). Windows starts its replies at 128, phones, Macs and Linux at 64."""
    if WIN:
        try:
            return _echo(ip)
        except (OSError, AttributeError):
            pass
    out = run(["ping", "-n", "1", "-w", "900", ip] if WIN else ["ping", "-c", "1", "-W", "1", ip], 5)
    # A reply line contains TTL in every Windows language.
    if "ttl" not in out.lower():
        return None, None
    m, t = re.search(r"[=<]\s*(\d+(?:\.\d+)?)\s*ms", out), re.search(r"ttl\s*[=:]\s*(\d+)", out, re.I)
    return max(1, round(float(m.group(1)))) if m else None, int(t.group(1)) if t else None


def ping_ms(ip):
    return ping(ip)[0]


# ---------- who made it ----------

_vendors = None


def vendor(mac):
    global _vendors
    if _vendors is None:
        try:
            with open(os.path.join(HERE, "data", "vendors.json"), encoding="utf-8") as f:
                _vendors = {p: n for n, ps in json.load(f).items() for p in ps.split()}
        except (OSError, ValueError):
            _vendors = {}
    h = mac.replace(":", "")
    for size in (9, 7, 6):
        if h[:size] in _vendors:
            return _vendors[h[:size]]
    return ""


BRANDS = [("tenda", "Tenda"), ("huawei", "Huawei"), (r"tp-?link", "TP-Link"), ("xiaomi", "Xiaomi"), ("samsung", "Samsung"), ("apple", "Apple"), ("hikvision", "Hikvision"), ("dahua", "Dahua"),
          ("hewlett|hp inc", "HP"), ("fiberhome", "FiberHome"), ("zte", "ZTE"), ("d-link", "D-Link"), ("oppo", "OPPO"), ("vivo", "vivo"), ("realme", "realme"), ("infinix|tecno|transsion", "Infinix or Tecno"),
          ("sony", "Sony"), ("tcl", "TCL"), ("lg ", "LG"), ("asustek", "ASUS"), ("micro-star", "MSI"), ("nokia|alcatel", "Nokia"), ("routerboard|mikrotik", "MikroTik")]


def brand(maker):
    """The name people know: 'SHEN ZHEN TENDA TECHNOLOGY CO.' -> 'Tenda'"""
    for pat, name in BRANDS:
        if re.search(rf"\b(?:{pat})", maker, re.I):
            return name
    if not maker or maker == "Private":
        return ""
    first = " ".join(re.sub(r"[^\w &.-]", " ", maker).split()[:2])
    return re.sub(r"\s+(?:Technolog\w*|Inc\.?|Co\.?|Ltd\.?|Corp\w*|Electronics?|Communications?)$", "", first, flags=re.I).title() if first.isupper() else re.sub(r"\s+(?:Technolog\w*|Inc\.?|Co\.?|Ltd\.?|Corp\w*|Corporate)$", "", first)


def is_private_mac(mac):
    return bool(int(mac[:2], 16) & 2)


# ---------- what does it say about itself ----------

PORTS = {22: "SSH", 53: "DNS", 80: "Web page", 135: "Windows", 443: "Secure web page", 445: "File sharing", 515: "Printing",
         554: "Camera video", 631: "Printing", 1400: "Sonos", 3389: "Remote Desktop", 5555: "Android debug", 6668: "Tuya smart device",
         7000: "AirPlay", 8008: "Google Cast", 8009: "Google Cast", 8060: "Roku", 8080: "Web page", 9100: "Printing",
         9999: "Kasa smart plug", 3001: "LG TV", 32400: "Plex", 62078: "iPhone or iPad sync"}


def open_ports(ip):
    def check(p):
        try:
            with socket.create_connection((ip, p), timeout=0.8):
                return p
        except OSError:
            return None
    with cf.ThreadPoolExecutor(len(PORTS)) as pool:
        return [p for p in pool.map(check, PORTS) if p]


def web_title(ip, ports):
    """Title of the device's own web page. Routers and repeaters usually name themselves here."""
    for port in (80, 8080):
        if port in ports:
            try:
                c = http.client.HTTPConnection(ip, port, timeout=3)
                c.request("GET", "/", headers={"User-Agent": "HomeNOC"})
                r = c.getresponse()
                body = r.read(20000).decode("utf-8", "replace")
                server = r.getheader("Server") or ""
                realm = re.search(r'realm="([^"]{1,60})"', r.getheader("WWW-Authenticate") or "")
                c.close()
                m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
                title = unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else ""
                return (title or (realm.group(1) if realm else ""))[:80], server[:60]
            except (OSError, http.client.HTTPException):
                pass
    return "", ""


def netbios_name(ip):
    """Ask a Windows PC for its computer name."""
    q = b"\x12\x34\0\0\0\x01\0\0\0\0\0\0\x20CK" + b"A" * 30 + b"\0\0\x21\0\x01"
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1.2)
    try:
        s.sendto(q, (ip, 137))
        d = s.recvfrom(2048)[0]
        for i in range(d[56]):
            e = d[57 + i * 18:75 + i * 18]
            if e[15] == 0 and not e[16] & 0x80:
                return e[:15].decode("ascii", "replace").strip()
    except (OSError, IndexError):
        pass
    finally:
        s.close()
    return ""


def reverse_name(ip):
    try:
        n = socket.gethostbyaddr(ip)[0]
        return "" if n == ip else re.sub(r"\.(lan|local|home|localdomain|home\.arpa)$", "", n, flags=re.I)
    except OSError:
        return ""


def _collect(sock, seconds, handle):
    import time
    end = time.time() + seconds
    while (left := end - time.time()) > 0:
        sock.settimeout(left)
        try:
            data, addr = sock.recvfrom(9000)
        except OSError:
            break
        try:
            handle(data, addr[0])
        except (IndexError, ValueError, struct.error):
            pass


def _mcast(src):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((src, 0))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(src))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    return s


def ssdp(src, allowed):
    """Ask UPnP devices (routers, TVs, repeaters, speakers) to introduce themselves."""
    seen = {}

    def handle(data, ip):
        head = dict(re.findall(r"^([\w-]+):[ \t]*(.*?)\r?$", data.decode("utf-8", "replace"), re.M))
        head = {k.upper(): v for k, v in head.items()}
        d = seen.setdefault(ip, {"types": set(), "locations": set(), "server": ""})
        d["types"].add(head.get("ST", ""))
        d["server"] = head.get("SERVER", d["server"])
        if head.get("LOCATION"):
            d["locations"].add(head["LOCATION"])
    try:
        s = _mcast(src)
        for st in ("ssdp:all", "upnp:rootdevice", "urn:schemas-upnp-org:device:InternetGatewayDevice:1", "urn:schemas-upnp-org:device:WLANAccessPointDevice:1"):
            s.sendto(f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {st}\r\n\r\n'.encode(), ("239.255.255.250", 1900))
        _collect(s, 3.5, handle)
        s.close()
    except OSError:
        return {}
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    out = {}
    for ip, d in seen.items():
        if ip not in allowed:
            continue
        info = {"types": " ".join(sorted(d["types"])), "server": d["server"]}
        for loc in list(d["locations"])[:3]:
            if urlsplit(loc).scheme == "http" and urlsplit(loc).hostname == ip:  # only ask the device itself
                try:
                    xml = direct.open(loc, timeout=3).read(60000).decode("utf-8", "replace")
                    for tag in ("friendlyName", "manufacturer", "modelName", "modelDescription"):
                        m = re.search(rf"<{tag}>\s*([^<]{{1,120}}?)\s*</{tag}>", xml)
                        if m and tag not in info:
                            info[tag] = unescape(m.group(1))
                    info["types"] += " " + " ".join(re.findall(r"<deviceType>([^<]+)<", xml))
                except (OSError, ValueError, http.client.HTTPException):
                    pass
        out[ip] = info
    return out


MDNS = ["_services._dns-sd._udp", "_googlecast._tcp", "_airplay._tcp", "_raop._tcp", "_companion-link._tcp", "_ipp._tcp", "_printer._tcp",
        "_hap._tcp", "_spotify-connect._tcp", "_androidtvremote2._tcp", "_workstation._tcp", "_smb._tcp", "_sonos._tcp", "_http._tcp"]


def _dns_name(d, i):
    parts, end, hops = [], None, 0
    while True:
        n = d[i]
        if n == 0:
            return ".".join(parts), (end if end is not None else i + 1)
        if n & 0xC0 == 0xC0:
            end = end if end is not None else i + 2
            i = (n & 0x3F) << 8 | d[i + 1]
            hops += 1
            if hops > 20:
                raise ValueError("loop")
        else:
            parts.append(d[i + 1:i + 1 + n].decode("utf-8", "replace"))
            i += n + 1


def parse_mdns(d):
    """Returns (service types, names, text records) from one mDNS reply."""
    qd, an, ns, ar = struct.unpack(">4H", d[4:12])
    i, services, names, txt = 12, set(), [], {}
    for _ in range(qd):
        i = _dns_name(d, i)[1] + 4
    for _ in range(an + ns + ar):
        name, i = _dns_name(d, i)
        kind, _, _, size = struct.unpack(">HHIH", d[i:i + 10])
        i += 10
        m = re.search(r"(_[\w-]+)\._(?:tcp|udp)", name)
        if m and m.group(1) != "_services":
            services.add(m.group(1))
        if kind == 12 and m:
            target = _dns_name(d, i)[0]
            if name.startswith("_services"):
                services.add(target.split(".")[0])
            else:
                names.append(target.split("._")[0])
        elif kind == 12 and name.endswith(".in-addr.arpa"):
            names.append(re.sub(r"\.local$", "", _dns_name(d, i)[0]))
        elif kind == 1:
            names.append(re.sub(r"\.local$", "", name))
        elif kind == 16:
            j = i
            while j < i + size:
                k, _, v = d[j + 1:j + 1 + d[j]].decode("utf-8", "replace").partition("=")
                txt[k.lower()] = v[:80]
                j += d[j] + 1
        i += size
    return services, names, txt


def mdns(src, allowed):
    """Ask Apple, Google, printer and smart home devices for their names."""
    out = {}

    def handle(data, ip):
        if ip not in allowed:
            return
        s, n, t = parse_mdns(data)
        d = out.setdefault(ip, {"services": set(), "names": [], "txt": {}})
        d["services"] |= s
        d["names"] += [x for x in n if x not in d["names"]]
        d["txt"].update(t)
    try:
        s = _mcast(src)

        def ask(name, group, port, cls):
            q = b"".join(bytes([len(p)]) + p.encode() for p in name.split("."))
            s.sendto(b"\0\0\0\0\0\x01\0\0\0\0\0\0" + q + b"\0\0\x0c" + cls, (group, port))
        for svc in MDNS:
            ask(svc + ".local", "224.0.0.251", 5353, b"\x80\x01")
        for ip in allowed:  # "who has this address?" Apple and Android answer the first, Windows the second
            back = ".".join(reversed(ip.split("."))) + ".in-addr.arpa"
            ask(back, "224.0.0.251", 5353, b"\x80\x01")
            ask(back, "224.0.0.252", 5355, b"\0\x01")
        _collect(s, 3, handle)
        s.close()
    except OSError:
        pass
    return out


# ---------- listening: devices introduce themselves when they join ----------

def parse_dhcp(d):
    """Read a device's request to join the network. It carries the real hardware address, even through a repeater."""
    if len(d) < 241 or d[0] != 1 or d[2] != 6 or d[236:240] != b"\x63\x82\x53\x63":
        return None
    opt, i = {}, 240
    while i + 1 < len(d) and d[i] != 255:
        if d[i] == 0:
            i += 1
            continue
        opt[d[i]] = d[i + 2:i + 2 + d[i + 1]]
        i += 2 + d[i + 1]
    kind = opt.get(53, b"\0")[:1]
    if kind not in (b"\x01", b"\x03"):
        return None
    text = lambda b: re.sub(r"[^\w .()'-]", "", b.decode("utf-8", "replace")).strip()[:60]
    want = opt.get(50, b"") if len(opt.get(50, b"")) == 4 else d[12:16]
    return {"mac": ":".join(f"{b:02x}" for b in d[28:34]), "ip": socket.inet_ntoa(want) if kind == b"\x03" and any(want) else "",
            "host": text(opt.get(12, b"")) or text(opt.get(81, b"")[3:]).split(".")[0], "os": dhcp_os(text(opt.get(60, b"")), list(opt.get(55, b"")))}


def dhcp_os(maker, wants):
    """The system, from the vendor text and the list of settings it asks for."""
    m = re.match(r"android-dhcp-?(\w*)", maker, re.I)
    if m:
        return f"Android {m.group(1)}".strip()
    if maker.startswith("MSFT"):
        return "Xbox" if "XBOX" in maker else "Windows"
    if wants[:9] == [1, 121, 3, 6, 15, 108, 114, 119, 252]:
        return "macOS" if wants[9:] else "iOS"
    if wants[:4] == [1, 121, 3, 6] and 119 in wants and 252 in wants:
        return "Apple"
    return ""


def listen(port, group="", src=""):
    """Yield (data, sender) for every packet that reaches this port. Raises OSError if the port is taken."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.bind(("", port))
        if group:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(group) + socket.inet_aton(src))
        s.settimeout(60)
        while True:
            try:
                data, addr = s.recvfrom(9000)
            except socket.timeout:
                yield None, ""
                continue
            except ConnectionResetError:  # Windows reports an unreachable peer this way
                continue
            yield data, addr[0]
    finally:
        s.close()


# ---------- Wi-Fi ----------

def parse_wifi(iface, networks):
    """Read `netsh wlan` output: my signal, and every transmitter using my network name."""
    def field(name):
        m = re.search(rf"^\s*{name}\s*:\s*(.+?)\s*$", iface, re.M | re.I)
        return m.group(1) if m else ""
    ssid = field("SSID")
    if not ssid:
        return {}
    w = {"ssid": ssid, "bssid": field("(?:AP )?BSSID").lower(), "signal": int(re.sub(r"\D", "", field("Signal")) or 0), "channel": field("Channel"),
         "radio": field("Radio type"), "rate": field(r"Receive rate \(Mbps\)"), "aps": [], "nets": []}
    for block in re.split(r"^SSID \d+\s*:", networks, flags=re.M)[1:]:
        name = block.split("\n")[0].strip()
        for part in re.split(r"^\s*BSSID \d+\s*:", block, flags=re.M)[1:]:
            sig, ch = re.search(r"(\d+)%", part), re.search(r"\s:\s+(\d{1,3})\s*$", part, re.M)  # the first plain number is the channel
            one = {"bssid": part.split("\n")[0].strip().lower(), "signal": int(sig.group(1)) if sig else 0, "channel": ch.group(1) if ch else ""}
            if ch:
                band = re.search(r"\b(2[.,]4|5|6) GHz", part)
                w["nets"].append({"ssid": name or "Hidden network", "signal": one["signal"], "channel": int(ch.group(1)), "band": band.group(1).replace(",", ".") if band else "2.4" if int(ch.group(1)) <= 14 else "5"})
            if name == ssid:
                w["aps"].append(one)
    return w


def same_box(a, b):
    """Radios inside one box have nearly the same hardware address."""
    x, y = a.split(":"), b.split(":")
    return len(x) == len(y) == 6 and x[1:5] == y[1:5] and abs(int(x[5], 16) - int(y[5], 16)) < 16


def wifi():
    if not WIN:
        return {}
    return parse_wifi(run(["netsh", "wlan", "show", "interfaces"]), run(["netsh", "wlan", "show", "networks", "mode=bssid"]))


# ---------- what kind of device is it ----------

NET_MAKERS = r"tp-?link|tenda|d-link|netgear|mercusys|mikrotik|routerboard|ubiquiti|zyxel|zte|linksys|belkin|totolink|cudy|ruijie|keenetic|eero|aruba|ruckus|cambium|fiberhome|sagemcom|arcadyan|technicolor|sercomm"
RULES = [  # type, field, pattern, confidence, reason
    ("repeater", "text", r"repeater|extender|range ?ext|wifi booster|\bRE\d{3}\b|\bWA\d{3,4}RE?\b|\bmesh\b|\bdeco\b", 90, "It calls itself a repeater, extender or mesh unit"),
    ("repeater", "upnp", r"WLANAccessPoint", 85, "It announces itself as a Wi-Fi access point"),
    ("router", "upnp", r"InternetGatewayDevice", 90, "It announces itself as an internet gateway"),
    ("printer", "services", r"_ipp|_printer|_pdl", 95, "It offers printing"),
    ("printer", "ports", r"\b(9100|515|631)\b", 85, "Its printing port is open"),
    ("camera", "text", r"camera|ipcam|xiongmai|uniview|tiandy|axis communications|\bcam\b|hikvision|dahua|\bDVR\b|\bNVR\b|webcam|reolink|ezviz", 85, "Its name or maker is a camera"),
    ("console", "text", r"playstation|\bps[345]\b|xbox|nintendo|sony interactive", 90, "Its name or maker is a game console"),
    ("tv", "text", r"\btv\b|bravia|webos|tizen|roku|chromecast|shield|fire ?tv|android ?tv|\bqled\b|vizio|hisense|\btcl\b", 85, "Its name or maker is a TV"),
    ("tv", "ports", r"\b(3001|8060)\b", 80, "A TV control port is open"),
    ("tv", "services", r"_androidtvremote", 90, "It offers Android TV remote control"),
    ("speaker", "text", r"sonos|homepod|echo|google home|nest (?:mini|audio|hub)|soundbar|speaker|bose|harman", 85, "Its name or maker is a speaker"),
    ("tablet", "text", r"ipad|tablet|\btab\b|galaxy tab|kindle", 85, "Its name is a tablet"),
    ("phone", "text", r"iphone|android|phone|galaxy|redmi|\bpoco\b|pixel|oneplus|infinix|tecno|itel|vivo|oppo|realme|honor|huawei-?(?:p|y|nova|mate)", 80, "Its name or maker is a phone"),
    ("console", "os", r"Xbox", 95, "It said it is an Xbox when it joined"),
    ("computer", "os", r"Windows|macOS", 92, "It said which system it runs when it joined, and that is a computer system"),
    ("laptop", "text", r"laptop|macbook|notebook|thinkpad|ideapad|elitebook|probook|latitude|inspiron", 85, "Its name is a laptop"),
    ("nas", "text", r"synology|qnap|\bnas\b|western digital|plex", 85, "Its name or maker is network storage"),
    ("tv", "ports", r"\b800[89]\b", 65, "It accepts Google Cast"),
    ("computer", "text", r"desktop-|\bwin-", 88, "It has a name Windows gives to PCs and laptops"),
    ("desktop", "text", r"\bimac\b|mac ?mini|\bpc\b", 80, "Its name is a computer"),
    ("smart", "ports", r"\b(6668|9999)\b", 85, "A smart plug or bulb port is open"),
    ("smart", "text", r"tuya|espressif|shelly|sonoff|smart ?life|philips hue|signify|wiz|bulb|plug|yeelight|broadlink|tapo|kasa", 80, "Its maker builds smart home parts"),
    ("phone", "os", r"Android|iOS", 88, "It said it runs a phone system when it joined"),
    ("phone", "ports", r"\b62078\b", 85, "The iPhone and iPad sync port is open"),
    ("computer", "ports", r"\b(135|3389|445)\b", 80, "Windows sharing ports are open"),
    ("computer", "answers", r"windows", 80, "It answers pings the way Windows does"),
    ("phone", "text", r"xiaomi|samsung|motorola|transsion|hmd global", 45, "This maker mostly builds phones"),
    ("computer", "text", r"intel corporate|azurewave|liteon|lite-on|hon hai|rivet|quanta|compal|dell|lenovo|hewlett|\bhp\b|asustek|acer|micro-star", 45, "This maker mostly builds computer parts"),
]


def classify(d):
    """Returns (type, confidence %, reason)."""
    if d.get("gateway"):
        return "router", 100, "Your PC sends all internet traffic through it"
    if d.get("self"):
        return d["self"], 100, "This is the PC running Home NOC"
    if d.get("ap_match"):
        return "repeater", 90, "It broadcasts your Wi-Fi name but is not your main router"
    # Behind a repeater the hardware address is the repeater's, so its maker says nothing about this device.
    hidden, ttl = d.get("hidden"), d.get("ttl") or 0
    text = " ".join(str(d.get(k) or "") for k in ("name", "title", "server", "model") + (() if hidden else ("vendor",)))
    fields = {"text": text, "os": d.get("os") or "", "answers": "windows" if 64 < ttl <= 128 else "", "upnp": d.get("upnp") or "", "services": " ".join(d.get("services") or []), "ports": " ".join(map(str, d.get("ports") or []))}
    ports = set(d.get("ports") or [])
    for kind, field, pat, conf, why in RULES:
        if conf >= 50 and re.search(pat, fields[field], re.I):
            return kind, conf, why
    maker = re.search(NET_MAKERS, text, re.I)
    if ports & {80, 443, 8080} and (maker or 53 in ports):
        return "repeater", 70, "Made by a network brand and has an admin page, but is not your main router"
    for kind, field, pat, conf, why in RULES:
        if conf < 50 and re.search(pat, fields[field], re.I):
            return kind, conf, why
    if d.get("private_mac") and not hidden:
        return ("phone", 75, "It hides its real hardware address and answers pings like a phone") if 0 < ttl <= 64 else ("phone", 60, "It hides its real hardware address, as phones do")
    if 0 < ttl <= 64 and not ports and not maker:
        return "phone", 45, "It answers pings like Android or Apple, not like Windows, and has no open services"
    if hidden:
        return "unknown", 0, "It sits behind a repeater that hides its details, and it gave no clues about itself"
    if maker:
        return "unknown", 0, "Its network chip comes from a brand that makes routers and also Wi-Fi adapters for PCs. It has no settings page, so it is probably not a repeater"
    return "unknown", 0, "It gave no clues about itself"
