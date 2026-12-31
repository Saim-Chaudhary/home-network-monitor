"""Reads data use from the router.
Whole-house totals: UPnP, no password, works on many home routers.
Per-device totals: only OpenWrt (nlbwmon) and MikroTik (RouterOS 7) offer an open way to read them."""
import base64, http.client, json, re, socket
from html import unescape
from urllib.parse import quote, urljoin, urlsplit


def _get(host, port, method, path, body=None, headers=None, timeout=5):
    c = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        return r.status, r.read(3_000_000).decode("utf-8", "replace")
    finally:
        c.close()


# ---------- UPnP: totals and opened ports ----------

def find_igd(src, gw, port=1900):
    """Find the router's UPnP control addresses. Only ever talks to the router itself."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    places = set()
    try:
        s.bind((src, 0))
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        for st in ("urn:schemas-upnp-org:device:InternetGatewayDevice:1", "urn:schemas-upnp-org:device:InternetGatewayDevice:2", "upnp:rootdevice"):
            for to in ("239.255.255.250", gw):
                s.sendto(f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {st}\r\n\r\n'.encode(), (to, port))
        s.settimeout(3)
        for _ in range(60):
            data, addr = s.recvfrom(4096)
            m = re.search(rb"^location:\s*(\S+)", data, re.I | re.M)
            if addr[0] == gw and m:
                places.add(m[1].decode("ascii", "ignore"))
    except OSError:
        pass
    finally:
        s.close()
    for place in places:
        u = urlsplit(place)
        if u.scheme != "http" or u.hostname != gw:
            continue
        try:
            _, xml = _get(gw, u.port or 80, "GET", u.path or "/")
        except (OSError, http.client.HTTPException):
            continue
        igd = read_igd(xml, place, gw)
        if igd["services"]:
            return igd
    return None


def read_igd(xml, place, gw):
    def tag(t, x=xml):
        m = re.search(rf"<{t}>\s*([^<]*?)\s*</{t}>", x)
        return unescape(m[1]) if m else ""
    out = {"maker": tag("manufacturer")[:60], "model": " ".join(filter(None, (tag("modelName"), tag("modelNumber"))))[:60], "services": {}}
    for block in re.findall(r"<service>(.*?)</service>", xml, re.S):
        kind, url = tag("serviceType", block), urljoin(tag("URLBase") or place, tag("controlURL", block))
        name = kind.split(":")[-2] if kind.count(":") > 1 else ""
        if name in ("WANCommonInterfaceConfig", "WANIPConnection", "WANPPPConnection") and urlsplit(url).hostname == gw:
            out["services"].setdefault(name, []).append((kind, url))
    return out


def soap(service, action, **args):
    kind, url = service
    u = urlsplit(url)
    body = f'<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{action} xmlns:u="{kind}">' + "".join(f"<{k}>{v}</{k}>" for k, v in args.items()) + f"</u:{action}></s:Body></s:Envelope>"
    status, text = _get(u.hostname, u.port or 80, "POST", u.path + ("?" + u.query if u.query else ""), body.encode(), {"Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{kind}#{action}"'})
    if status != 200:
        raise OSError(f"router answered {status}")
    return {k: unescape(v) for k, v in re.findall(r"<(?:\w+:)?(New\w+)[^>]*>([^<]*)<", text)}


def totals(igd):
    """(bytes down, bytes up) for the whole house, or None."""
    for s in igd["services"].get("WANCommonInterfaceConfig", []):
        try:
            return int(soap(s, "GetTotalBytesReceived")["NewTotalBytesReceived"]), int(soap(s, "GetTotalBytesSent")["NewTotalBytesSent"])
        except (OSError, KeyError, ValueError, http.client.HTTPException):
            pass
    return None


def opened_ports(igd):
    """Ports that devices have asked the router to open to the internet."""
    out = []
    for s in igd["services"].get("WANIPConnection", []) + igd["services"].get("WANPPPConnection", []):
        for i in range(64):
            try:
                m = soap(s, "GetGenericPortMappingEntry", NewPortMappingIndex=i)
                if m.get("NewEnabled", "1") != "0":
                    out.append({"outside": int(m["NewExternalPort"]), "inside": int(m["NewInternalPort"]), "ip": m["NewInternalClient"], "proto": m.get("NewProtocol", "TCP"), "note": m.get("NewPortMappingDescription", "")[:50]})
            except (OSError, KeyError, ValueError, http.client.HTTPException):
                break
    return out


def grew(old, new):
    """Bytes since the last reading. Many routers count in 32 bits and start again at 4 GB."""
    if new >= old:
        return new - old
    wrapped = new + 2 ** 32 - old
    return wrapped if old < 2 ** 32 and wrapped < 2 ** 30 else 0


# ---------- per device ----------

class LoginError(Exception):
    pass


class OpenWrt:
    title = "OpenWrt"

    def __init__(self, host, user, password, port=80):
        self.host, self.port, self.login = host, port, (user or "root", password)
        self.sid = None

    def _ubus(self, *params):
        status, text = _get(self.host, self.port, "POST", "/ubus", json.dumps({"jsonrpc": "2.0", "id": 1, "method": "call", "params": list(params)}), {"Content-Type": "application/json"})
        if status != 200:
            raise OSError("not OpenWrt")
        return json.loads(text).get("result")

    def start(self):
        r = self._ubus("0" * 32, "session", "login", {"username": self.login[0], "password": self.login[1]})
        if not r:
            raise OSError("not OpenWrt")
        if r[0] != 0 or len(r) < 2:
            raise LoginError
        self.sid = r[1]["ubus_rpc_session"]

    def read(self):
        for attempt in (0, 1):
            if not self.sid:
                self.start()
            cmd = "/usr/libexec/nlbwmon-action download -g family,mac,ip,layer7 -o -rx_bytes,-tx_bytes"
            status, text = _get(self.host, self.port, "POST", "/cgi-bin/cgi-exec", f"sessionid={quote(self.sid)}&command={quote(cmd)}&stderr=0", {"Content-Type": "application/x-www-form-urlencoded"}, 15)
            if status == 200:
                break
            self.sid = None  # the session ran out: log in once more
        else:
            raise OSError("Logged in, but traffic data is missing. Install the package luci-app-nlbwmon on the router.")
        try:
            d = json.loads(text)
            m, rx, tx = (d["columns"].index(k) for k in ("mac", "rx_bytes", "tx_bytes"))
        except (ValueError, KeyError):
            raise OSError("Logged in, but traffic data is missing. Install the package luci-app-nlbwmon on the router.")
        out = {}
        for row in d["data"]:
            e = out.setdefault(str(row[m]).lower(), [0, 0])
            e[0] += int(row[rx])
            e[1] += int(row[tx])
        return out


class MikroTik:
    title = "MikroTik"

    def __init__(self, host, user, password, port=80):
        self.host, self.port = host, port
        self.auth = "Basic " + base64.b64encode(f"{user or 'admin'}:{password}".encode()).decode()

    def start(self):
        self.read()

    def read(self):
        status, text = _get(self.host, self.port, "GET", "/rest/ip/kid-control/device", None, {"Authorization": self.auth})
        if status == 401:
            raise LoginError
        if status != 200:
            raise OSError("not MikroTik")
        return {d["mac-address"].lower(): [int(d.get("bytes-down", 0)), int(d.get("bytes-up", 0))] for d in json.loads(text) if "mac-address" in d}


def connect(host, kind, user, password, port=80):
    """Try the chosen router type, or both. Raises LoginError or OSError with a plain reason."""
    kinds = {"openwrt": [OpenWrt], "mikrotik": [MikroTik]}.get(kind, [OpenWrt, MikroTik])
    for K in kinds:
        r = K(host, user, password, port)
        try:
            r.start()
        except (OSError, ValueError, KeyError, AttributeError, http.client.HTTPException):
            continue
        return r
    raise OSError("This router does not offer per-device data in a way Home NOC can read yet.")
