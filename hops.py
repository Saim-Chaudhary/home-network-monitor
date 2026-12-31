"""Who owns the machines on the way? Looks up the company and country behind an internet address.

Asks Team Cymru's public address list through a DNS question over HTTPS. The country is where the
address or company is registered, which is not always where the machine stands.
"""
import http.client, ipaddress, json, re
import concurrent.futures as cf

# Well-known networks, with the name people know.
KNOWN = {9541: "StormFiber (Cybernet)", 15169: "Google", 396982: "Google Cloud", 13335: "Cloudflare", 32934: "Meta (Facebook, WhatsApp, Instagram)", 16509: "Amazon", 14618: "Amazon", 8075: "Microsoft",
         2906: "Netflix", 40027: "Netflix", 20940: "Akamai", 16625: "Akamai", 36459: "GitHub", 14907: "Wikimedia (Wikipedia)", 54113: "Fastly", 17557: "PTCL", 714: "Apple", 13414: "X (Twitter)"}
PROVIDER_RANGE = ipaddress.ip_network("100.64.0.0/10")
_cache = {}


def _txt(name):
    """One DNS TXT answer, or ''."""
    for host, path in (("dns.google", "/resolve"), ("cloudflare-dns.com", "/dns-query")):
        c = http.client.HTTPSConnection(host, timeout=4)
        try:
            c.request("GET", f"{path}?name={name}&type=TXT", headers={"Accept": "application/dns-json", "User-Agent": "HomeNOC"})
            r = c.getresponse()
            if r.status == 200:
                found = [a.get("data", "") for a in json.loads(r.read(20000)).get("Answer", []) if a.get("type") == 16]
                return found[0].replace('"', "") if found else ""
        except (OSError, ValueError, AttributeError, http.client.HTTPException):
            pass
        finally:
            c.close()
    return None


def tidy(name):
    """'CYBERNET-AP - Cyber Internet Services (Pvt) Ltd., PK' -> 'Cyber Internet Services'"""
    name = re.sub(r",\s*[A-Z]{2}$", "", name.strip())
    if " - " in name:
        name = name.split(" - ", 1)[1]
    name = re.sub(r"^[A-Z0-9]+(?:-[A-Z0-9]+)+\s+(?=\S)", "", name)
    for _ in range(3):
        name = re.sub(r"[\s,]*(?:\((?:pvt|private|smc-pvt)\.?\)|\b(?:pvt|private|ltd|limited|llc|inc|corp|corporation|gmbh|plc|co|fz-llc|s\.?a|ab|b\.?v)\b)\.?$", "", name.strip(), flags=re.I)
    return name.strip(" ,.-")[:60]


def owner(ip):
    """Returns {'org', 'cc'}, or {} when nobody is listed."""
    if not ip or not ipaddress.ip_address(ip).is_global:
        return {}
    if ip not in _cache:
        first = _txt(".".join(reversed(ip.split("."))) + ".origin.asn.cymru.com")
        if first is None:
            return {}  # lookup failed, so try again next time
        p = [x.strip() for x in first.split("|")]
        got = {}
        if len(p) >= 3 and (n := re.match(r"\d+", p[0])):
            q = [x.strip() for x in (_txt(f"AS{n[0]}.asn.cymru.com") or "").split("|")]
            cc = q[1] if len(q) >= 5 and q[1] else p[2]
            got = {"org": KNOWN.get(int(n[0])) or tidy(q[-1] if len(q) >= 5 else "") or f"Network {n[0]}", "cc": cc if re.fullmatch("[A-Z]{2}", cc) else ""}
        if len(_cache) > 2000:
            _cache.clear()
        _cache[ip] = got
    return _cache[ip]


def name_owners(hops, dest):
    """Adds 'org', 'cc' and 'likely' to each hop. Returns (hops, owner of the destination)."""
    with cf.ThreadPoolExecutor(8) as pool:
        *found, last = pool.map(owner, [h["ip"] for h in hops] + [dest])
    out = [{**h, **o} for h, o in zip(hops, found)]
    for i, h in enumerate(out):
        if h.get("org") or h["where"] in ("Your router", "Destination"):
            continue
        before = next((x for x in reversed(out[:i]) if x.get("org")), None)
        after = next((x for x in out[i + 1:] if x.get("org")), None)
        inside = h["ip"] and (ipaddress.ip_address(h["ip"]).is_private or ipaddress.ip_address(h["ip"]) in PROVIDER_RANGE)
        # A private address has no listed owner. It belongs to the network around it.
        near = before if inside and before else after if inside and (h["n"] > 2 or h["where"] == "Provider network") else before if before and after and before["org"] == after["org"] else None
        if near:
            h.update(org=near["org"], cc=near["cc"], likely=True)
    return out, last
