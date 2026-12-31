<p align="center"><img src="docs/banner.svg" alt="Home NOC, a home network monitor: see who is on your Wi-Fi, what is slow, and what to do about it" width="100%"></p>

<h1 align="center">Home NOC: a home network monitor for Windows</h1>

<p align="center">See who is on your Wi-Fi, find out why the internet is slow, and check your router for risky settings.<br>A live network monitoring dashboard that runs on your own PC and opens in your browser.</p>

<p align="center">
  <img src="https://cdn.jsdelivr.net/npm/devicon@2.18.0/icons/python/python-original.svg" alt="Python" title="Python" width="46" height="46">&nbsp;&nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/npm/devicon@2.18.0/icons/javascript/javascript-original.svg" alt="JavaScript" title="JavaScript" width="46" height="46">&nbsp;&nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/npm/devicon@2.18.0/icons/html5/html5-original.svg" alt="HTML5" title="HTML5" width="46" height="46">&nbsp;&nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/npm/devicon@2.18.0/icons/css3/css3-original.svg" alt="CSS3" title="CSS3" width="46" height="46">&nbsp;&nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/npm/devicon@2.18.0/icons/windows11/windows11-original.svg" alt="Windows" title="Windows" width="46" height="46">
</p>

<p align="center"><a href="https://saim-chaudhary.github.io/home-network-monitor/"><b>Website</b></a> · <a href="#get-started">Get started</a> · <a href="#what-you-get">What you get</a> · <a href="#privacy">Privacy</a> · <a href="#questions">Questions</a> · <a href="docs/MANUAL.txt">Full manual</a></p>

<img src="docs/home.gif" alt="Home page of the dashboard with internet status, a to-do list and a live world map of server response times" width="100%">

<p align="center"><sub>All pictures show the built-in sample data, not a real network.</sub></p>

## What you get

### Who is on my Wi-Fi?

Every phone, PC, TV, camera and repeater the app can find, drawn as a live map. When a device leaves, it fades within seconds. When a new one joins, the app asks if it is yours.

<img src="docs/devices.gif" alt="Live map of devices on the home Wi-Fi, with a phone going offline" width="100%">

### Why is my internet slow?

- **Speed tests by themselves**, with your slowest hours marked.
- **An outage log** that separates faults at home from faults at your provider.
- **A PDF report** of outages and speeds, ready to send to your internet provider.
- **Wi-Fi channel advice**, based on the networks around you.

### Which game server has the lowest ping?

Live ping by city for Valorant, PUBG, PUBG Mobile, Counter-Strike 2 and Fortnite, rated from Great to Laggy.

<img src="docs/game-ping.gif" alt="Live game server ping by city, with Mumbai rated best for Valorant" width="100%">

CS2 and Fortnite are measured to the companies' own machines. The others do not allow that, so the app times a machine in the same or the most likely city and labels it as an estimate.

### Where does my data go?

A traceroute that a beginner can read: which company owns each hop, where it is registered, and what the delay means.

<img src="docs/journey.gif" alt="Visual traceroute from a home PC through the internet provider to Google" width="100%">

### Is my network safe?

A check for risky open ports on routers, repeaters and cameras, with a plain explanation of each fix. It guesses no passwords and changes nothing.

## Get started

You need Windows 10 or 11 and [Python 3.9 or newer](https://www.python.org/downloads/). There are no packages to install.

1. Click **Code**, then **Download ZIP**, and extract it.
2. Double-click **`START.bat`**. Your browser opens `http://127.0.0.1:8770`.
3. If Windows Firewall asks about Python, allow **Private networks**.

Want a look first? Double-click **`PREVIEW WITH SAMPLE DATA.bat`**. To stop the app, close the black window.

## How it works

```mermaid
flowchart LR
    A[Your router and devices] -->|ARP, ping, mDNS, UPnP| B[Python server on your PC]
    C[Internet servers] -->|response times, speed tests| B
    B -->|live updates| D[Dashboard in your browser]
    B --> E[(History, saved on your PC)]
```

| Part | Built with |
|---|---|
| Server, scanner and PDF report | Python, standard library only |
| Dashboard, drawings and animations | HTML, CSS and plain JavaScript |
| Live updates | Server-Sent Events |

<details>
<summary><b>What each file does</b></summary>

| File | Job |
|---|---|
| `server.py` | Runs everything and serves the page |
| `netscan.py` | Finds devices and works out what they are |
| `router.py` | Reads data use from routers that allow it |
| `advice.py` | Security check and Wi-Fi channel advice |
| `games.py` | Game server ping |
| `hops.py` | Finds the owner of each hop |
| `report.py` | Makes the PDF |
| `demo.py` | Sample data for the preview |
| `web/` | The dashboard |

</details>

## Privacy

- The page opens only on your own PC. Other devices cannot reach it.
- Device names, alerts and history stay in `homenoc_data.json` in the app's folder. `.gitignore` keeps that file out of Git.
- There is no account and no tracking.
- To measure your connection, the app contacts public servers such as Google, Cloudflare and Amazon. The [manual](docs/MANUAL.txt) lists all of them.

**Use it only on a network you own or have permission to check.**

## Questions

**Does it work with my router?**
Finding devices works with most home routers. Data use for each device needs OpenWrt with nlbwmon, or MikroTik with RouterOS 7.9 or newer.

**Why does a device say "Unknown"?**
Some devices give no clues, mostly behind a repeater. Turn its Wi-Fi off and on while the app is open, or click it and set the type yourself.

**Why is a device missing?**
Guest Wi-Fi and "AP isolation" hide devices from each other. Use your main Wi-Fi and turn that setting off in the router.

**Does it run on Mac or Linux?**
It is made for Windows. The preview runs anywhere with `python3 server.py --demo`.

**How much data does it use?**
Automatic speed tests can use up to about 7 GB a month. You can run them less often or turn them off.

## Status

This is a young project, tested mostly with simulated networks. If something looks wrong, please open an issue with your router model. Check `homenoc.log` for private details before you share it.

## Credits

Device makers come from the IEEE registry through [oui-data](https://www.npmjs.com/package/oui-data), the map from Natural Earth through [world-atlas](https://github.com/topojson/world-atlas), the typeface is [Archivo](https://github.com/Omnibus-Type/Archivo), and the logos come from [Devicon](https://devicon.dev). The licences for the font and data are in [`licenses/`](licenses). Product names and logos belong to their owners.

Released under the [MIT License](LICENSE).
