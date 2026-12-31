"""Builds the monthly provider report as a PDF, with no extra packages."""
import calendar, datetime as dt, zlib

W = {"F1": [278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278]+[556]*10+[278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584],
     "F2": [278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278]+[556]*10+[333,333,584,584,584,611,975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500,389,280,389,584]}
INK, DIM, BLUE, RED, RULE, SOFT = (.06, .09, .11), (.34, .38, .42), (.094, .275, .878), (.85, .18, .13), (.84, .86, .87), (.93, .945, .945)
WIDE, TALL, M = 595, 842, 46


def width(s, size, font="F1"):
    return sum(W[font][ord(c) - 32] if 32 <= ord(c) < 127 else 556 for c in s) * size / 1000


class Pdf:
    def __init__(self):
        self.pages = []
        self.new_page()

    def new_page(self):
        self.pages.append([])
        self.y = M

    def need(self, h):
        if self.y + h > TALL - 60:
            self.new_page()

    def put(self, s):
        self.pages[-1].append(s)

    def rect(self, x, y, w, h, c):
        self.put("%.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f" % (*c, x, TALL - y - h, w, h))

    def line(self, x1, y1, x2, y2, c=RULE, w=.8, dash=""):
        self.put("%.3f %.3f %.3f RG %.2f w [%s] 0 d %.2f %.2f m %.2f %.2f l S" % (*c, w, dash, x1, TALL - y1, x2, TALL - y2))

    def text(self, x, y, s, size=10, font="F1", c=INK, align="l"):
        s = str(s)
        x -= width(s, size, font) * {"l": 0, "c": .5, "r": 1}[align]
        safe = s.encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)").decode("latin-1")
        self.put("BT %.3f %.3f %.3f rg /%s %.1f Tf %.2f %.2f Td (%s) Tj ET" % (*c, font, size, x, TALL - y, safe))

    def para(self, s, size=10, w=WIDE - 2 * M, c=INK, lead=1.45):
        words, row = s.split(), ""
        for word in words + [None]:
            if word is None or width(row + " " + word, size) > w:
                self.need(size * lead)
                self.y += size * lead
                self.text(M, self.y, row, size, c=c)
                row = word or ""
            else:
                row = (row + " " + word).strip()

    def head(self, s):
        self.need(70)
        self.y += 32
        self.text(M, self.y, s, 14, "F2")
        self.y += 6

    def build(self, title, foot):
        for i, p in enumerate(self.pages):
            p.append("%.3f %.3f %.3f rg BT /F1 8 Tf %d 30 Td (%s) Tj ET" % (*DIM, M, foot.encode("cp1252", "replace").decode("latin-1").replace("(", "").replace(")", "")))
            n = f"Page {i + 1} of {len(self.pages)}"
            p.append("%.3f %.3f %.3f rg BT /F1 8 Tf %.1f 30 Td (%s) Tj ET" % (*DIM, WIDE - M - width(n, 8), n))
        objs = [b"<< /Type /Catalog /Pages 2 0 R /Lang (en) >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
                b"<< /Title (" + title.encode("cp1252", "replace").replace(b"(", b"").replace(b")", b"") + b") /Producer (Home NOC) >>"]
        kids = []
        for p in self.pages:
            z = zlib.compress("\n".join(p).encode("latin-1", "replace"))
            objs.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(z) + z + b"\nendstream")
            objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>" % (WIDE, TALL, len(objs)))
            kids.append(len(objs))
        objs[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(b"%d 0 R" % k for k in kids))
        out, at = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n", []
        for i, o in enumerate(objs, 1):
            at.append(len(out))
            out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
        x = len(out)
        return out + b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % a for a in at) + b"trailer << /Size %d /Root 1 0 R /Info 5 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)


def long(sec):
    sec = int(sec)
    if sec < 60:
        return f"{sec} sec"
    h, m = sec // 3600, sec % 3600 // 60
    return f"{h} h {m} min" if h else f"{m} min"


def hour(h):
    return f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}"


def outside(o):
    """True when the router was working during the outage, so the fault was beyond the home."""
    return bool(o["n"]) and o["a"] / o["n"] >= .5


def by_hour(tests):
    h = {}
    for t in tests:
        e = h.setdefault(dt.datetime.fromtimestamp(t[0]).hour, [0, 0])
        e[0] += t[1]
        e[1] += 1
    return {k: [round(v[0] / v[1], 1), v[1]] for k, v in sorted(h.items())}


def figures(month, days, outages, tests):
    y, m = map(int, month.split("-"))
    start = dt.datetime(y, m, 1)
    end = dt.datetime(y + m // 12, m % 12 + 1, 1)
    a, b = start.timestamp(), end.timestamp()
    cut = [dict(o, s=max(a, o["s"]), e=min(b, o["e"])) for o in outages if o["s"] < b and o["e"] > a]
    ours, home = [o for o in cut if outside(o)], [o for o in cut if o["n"] and not outside(o)]
    tests = [t for t in tests if a <= t[0] < b]
    watched = sum(d["w"] for k, d in days.items() if k.startswith(month)) * 60
    down = sum(o["e"] - o["s"] for o in ours)
    avg = lambda i: round(sum(t[i] for t in tests) / len(tests), 1) if tests else None
    return {"y": y, "m": m, "outages": ours, "home": home, "tests": tests, "watched": watched, "down": down, "up_pct": max(0, 100 - down / watched * 100) if watched else None, "avg_down": avg(1), "avg_up": avg(2), "hours": by_hour(tests)}


def make(month, days, outages, tests, who):
    f, p = figures(month, days, outages, tests), Pdf()
    name = f"{calendar.month_name[f['m']]} {f['y']}"
    plan = float(who.get("plan_down") or 0)
    p.y = 62
    p.text(M, p.y, "Internet service report", 25, "F2")
    p.text(WIDE - M, p.y, name, 13, "F2", BLUE, "r")
    p.y += 20
    bits = [x for x in (who.get("provider") and "Provider: " + who["provider"], who.get("account") and "Account: " + who["account"], plan and f"Plan: {plan:g} Mbps download") if x]
    p.text(M, p.y, "     ".join(bits) or "Home internet connection", 10, c=DIM)
    p.y += 18
    slow = min(f["hours"].items(), key=lambda x: x[1][0]) if len(f["hours"]) >= 4 else None
    boxes = [("Available", f"{f['up_pct']:.2f}%" if f["up_pct"] is not None else "No data", f"of {long(f['watched'])} watched"), ("Provider outages", str(len(f["outages"])), long(f["down"]) + " in total" if f["outages"] else "none recorded"),
             ("Average download", f"{f['avg_down']} Mbps" if f["tests"] else "No tests", f"{f['avg_down'] / plan * 100:.0f}% of the plan" if plan and f["tests"] else f"{len(f['tests'])} tests"), ("Slowest hour", hour(slow[0]) if slow else "Not enough tests", f"{slow[1][0]} Mbps average" if slow else "")]
    bw = (WIDE - 2 * M - 30) / 4
    for i, (a, b, c) in enumerate(boxes):
        x = M + i * (bw + 10)
        p.rect(x, p.y, bw, 72, SOFT)
        p.text(x + 10, p.y + 18, a, 9, c=DIM)
        size = 17 if width(b, 17, "F2") < bw - 18 else 11
        p.text(x + 10, p.y + 42, b, size, "F2")
        p.text(x + 10, p.y + 60, c, 8.500, c=DIM)
    p.y += 84
    low = [t for t in f["tests"] if plan and t[1] < plan * .5]
    s = f"In {name}, the connection was watched for {long(f['watched'])}. "
    s += f"The provider's service failed {len(f['outages'])} time{'s' if len(f['outages']) != 1 else ''}, for {long(f['down'])} in total. The longest outage lasted {long(max(o['e'] - o['s'] for o in f['outages']))}. " if f["outages"] else "No outage on the provider's side was recorded. "
    if f["tests"]:
        s += f"{len(f['tests'])} speed tests averaged {f['avg_down']} Mbps download and {f['avg_up']} Mbps upload. "
        if plan:
            s += f"{len(low)} of them ({len(low) / len(f['tests']) * 100:.0f}%) were below half of the {plan:g} Mbps plan."
    p.para(s, 10.500)

    # downtime per day
    p.head("Downtime by day")
    n = calendar.monthrange(f["y"], f["m"])[1]
    mins = [0] * (n + 1)
    for o in f["outages"]:
        t = o["s"]
        while t < o["e"]:  # split outages that cross midnight
            d = dt.datetime.fromtimestamp(t)
            nxt = min(o["e"], (dt.datetime(d.year, d.month, d.day) + dt.timedelta(days=1)).timestamp())
            mins[d.day] += (nxt - t) / 60
            t = nxt
    top, step = max(10, *mins), (WIDE - 2 * M - 34) / n
    p.need(120)
    base = p.y + 96
    for frac in (0, .5, 1):
        yy = base - 78 * frac
        p.line(M + 34, yy, WIDE - M, yy)
        p.text(M + 28, yy + 3, f"{top * frac:.0f}", 8, c=DIM, align="r")
    for d in range(1, n + 1):
        x = M + 34 + (d - 1) * step
        if not days.get(f"{month}-{d:02d}", {}).get("w"):
            p.rect(x + 1, base - 4, step - 2, 4, RULE)
        elif mins[d]:
            h = max(2, mins[d] / top * 78)
            p.rect(x + 1.500, base - h, step - 3, h, RED)
        if d == 1 or d % 5 == 0:
            p.text(x + step / 2, base + 12, d, 8, c=DIM, align="c")
    p.y = base + 26
    p.text(M, p.y, "Minutes without internet. Short grey marks are days that were not watched.", 8.500, c=DIM)

    if f["hours"]:
        p.head("Download speed by hour of day")
        p.need(125)
        base, step = p.y + 96, (WIDE - 2 * M - 34) / 24
        top = max([plan] + [v[0] for v in f["hours"].values()]) * 1.08
        slowest = sorted(f["hours"], key=lambda h: f["hours"][h][0])[:3]
        for h, (v, _) in f["hours"].items():
            x = M + 34 + h * step
            p.rect(x + 2, base - v / top * 78, step - 4, v / top * 78, RED if h in slowest and len(f["hours"]) >= 6 else BLUE)
        for h in range(0, 24, 3):
            p.text(M + 34 + h * step + step / 2, base + 12, hour(h), 8, c=DIM, align="c")
        p.line(M + 34, base, WIDE - M, base)
        p.text(M + 28, base - 78 + 3, f"{top:.0f}", 8, c=DIM, align="r")
        if plan:
            yy = base - plan / top * 78
            p.line(M + 34, yy, WIDE - M, yy, INK, 1, "4 3")
            p.text(WIDE - M, yy - 3, f"Plan: {plan:g} Mbps", 8, "F2", align="r")
        p.y = base + 26
        p.text(M, p.y, "Average Mbps. The three slowest hours are red." if len(f["hours"]) >= 6 else "Average Mbps.", 8.500, c=DIM)

    def table(title, cols, rows):
        p.head(title)

        def top_row():
            p.y += 16
            for x, t, al in cols:
                p.text(x, p.y, t, 9, "F2", align=al)
            p.y += 5
            p.line(M, p.y, WIDE - M, p.y, INK, 1)
        top_row()
        for r in rows:
            if p.y + 17 > TALL - 60:
                p.new_page()
                top_row()
            p.y += 14
            for (x, _, al), t in zip(cols, r):
                p.text(x, p.y, t, 9.500, align=al)
            p.y += 4
            p.line(M, p.y, WIDE - M, p.y)
    stamp = lambda t: dt.datetime.fromtimestamp(t).strftime("%d %b, %I:%M:%S %p")
    if f["outages"]:
        table("Provider outages", [(M, "Started", "l"), (M + 170, "Ended", "l"), (WIDE - M, "Length", "r")], [(stamp(o["s"]), stamp(o["e"]), long(o["e"] - o["s"])) for o in f["outages"]])
    if f["tests"]:
        by_day = {}
        for x in f["tests"]:
            by_day.setdefault(dt.datetime.fromtimestamp(x[0]).strftime("%d %b"), []).append(x)
        mean = lambda v: sum(v) / len(v)
        table("Speed by day", [(M, "Day", "l"), (M + 120, "Tests", "r"), (M + 230, "Average Mbps", "r"), (M + 320, "Lowest", "r"), (M + 420, "Average upload", "r"), (WIDE - M, "Of plan", "r")],
              [(d, len(v), f"{mean([x[1] for x in v]):.1f}", min(x[1] for x in v), f"{mean([x[2] for x in v]):.1f}", f"{mean([x[1] for x in v]) / plan * 100:.0f}%" if plan else "-") for d, v in by_day.items()])
    p.head("How this was measured")
    p.para("Home NOC runs on one PC in the home and opens a connection to 1.1.1.1 or 8.8.8.8 every few seconds. An outage starts when both fail twice in a row. "
           "It counts as the provider's only if the home router still answered at that time. " + (f"{len(f['home'])} other interruption{'s' if len(f['home']) != 1 else ''} looked like a home problem and {'are' if len(f['home']) != 1 else 'is'} left out. " if f["home"] else "") +
           "Time when the PC was off or asleep is not counted. Speed tests use speed.cloudflare.com. Wi-Fi and other devices in use can lower the results, so a wired test is stronger evidence.", 9.500, c=DIM)
    return p.build(f"Internet service report, {name}", f"Internet service report, {name}. Made {dt.date.today():%d %b %Y} by Home NOC.")
