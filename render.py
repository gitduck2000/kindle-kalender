"""Erzeugt ein 600x800 Graustufen-PNG mit Kalender und Wetter fuer einen Kindle 4.

Einstellungen ueber Umgebungsvariablen:
  ICAL_URLS      ein oder mehrere iCloud-Kalenderlinks (webcal:// oder https://), durch Leerzeichen/Zeilen getrennt
  ORT            Anzeigename des Orts, z. B. "Berlin"
  LAT, LON       Koordinaten fuer das Wetter
  TAGE           wie viele Tage Termine angezeigt werden (Standard 7)
  AUSGABE        Pfad der Bilddatei (Standard out/dashboard.png)
  DEMO=1         ohne Internet mit Beispieldaten zeichnen
"""
import datetime as dt
import os
import sys
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

TZ = ZoneInfo("Europe/Berlin")
W, H = 600, 800
FONT_DIR = "/usr/share/fonts/truetype/dejavu"

WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
WT_KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


# --- Wetter -----------------------------------------------------------------

def wetter_art(code):
    """WMO-Code -> (Symbolart, deutscher Text)."""
    if code == 0:
        return "sonne", "Sonnig"
    if code in (1, 2):
        return "wolke_sonne", "Heiter bis wolkig"
    if code == 3:
        return "wolke", "Bedeckt"
    if code in (45, 48):
        return "nebel", "Nebel"
    if code in (51, 53, 55, 56, 57):
        return "regen", "Nieselregen"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "regen", "Regen"
    if code in (71, 73, 75, 77, 85, 86):
        return "schnee", "Schnee"
    if code in (95, 96, 99):
        return "gewitter", "Gewitter"
    return "wolke", "Wechselhaft"


def hole_wetter(lat, lon):
    import requests
    r = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat, "longitude": lon,
            "current": "temperature_2m,weather_code",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "Europe/Berlin", "forecast_days": 8,
        },
        timeout=20,
    )
    r.raise_for_status()
    d = r.json()
    tage = []
    for i, datum in enumerate(d["daily"]["time"]):
        tage.append({
            "datum": dt.date.fromisoformat(datum),
            "code": d["daily"]["weather_code"][i],
            "max": d["daily"]["temperature_2m_max"][i],
            "min": d["daily"]["temperature_2m_min"][i],
            "regen": d["daily"]["precipitation_probability_max"][i],
        })
    return {"temp": d["current"]["temperature_2m"], "code": d["current"]["weather_code"], "tage": tage}


def zeichne_symbol(draw, art, cx, cy, s):
    """Einfaches Wettersymbol, s = Groesse in Pixel."""
    def sonne(x, y, r):
        draw.ellipse([x - r, y - r, x + r, y + r], outline=0, width=max(2, s // 20))
        import math
        for k in range(8):
            a = k * math.pi / 4
            draw.line([x + math.cos(a) * r * 1.4, y + math.sin(a) * r * 1.4,
                       x + math.cos(a) * r * 1.9, y + math.sin(a) * r * 1.9], fill=0, width=max(2, s // 20))

    def wolke(x, y, w):
        # Umriss-Technik: erst schwarze Form, dann etwas kleinere weisse Form darauf
        lw = max(2, s // 20)
        teile = [(x - w * 0.24, y + w * 0.04, w * 0.18), (x + w * 0.02, y - w * 0.06, w * 0.25),
                 (x + w * 0.27, y + w * 0.06, w * 0.16)]
        boden = y + w * 0.22
        for farbe, d in ((0, 0), (255, lw)):
            for bx, by, br in teile:
                r = br - d
                draw.ellipse([bx - r, by - r, bx + r, by + r], fill=farbe)
            draw.rectangle([x - w * 0.24, y + w * 0.04, x + w * 0.27, boden - d], fill=farbe)
            draw.rounded_rectangle([x - w * 0.42 + d, y + w * 0.0, x + w * 0.43 - d, boden - d],
                                   radius=w * 0.11, fill=farbe)

    if art == "sonne":
        sonne(cx, cy, s * 0.25)
    elif art == "wolke_sonne":
        sonne(cx - s * 0.12, cy - s * 0.12, s * 0.17)
        wolke(cx + s * 0.05, cy + s * 0.08, s * 0.75)
    elif art == "nebel":
        for k in range(4):
            y = cy - s * 0.2 + k * s * 0.13
            draw.line([cx - s * 0.35, y, cx + s * 0.35, y], fill=0, width=max(2, s // 18))
    else:
        wolke(cx, cy - s * 0.08, s * 0.85)
        lw = max(2, s // 22)
        if art == "regen":
            for k in (-1, 0, 1):
                x = cx + k * s * 0.18
                draw.line([x, cy + s * 0.22, x - s * 0.06, cy + s * 0.38], fill=0, width=lw)
        elif art == "schnee":
            for k in (-1, 0, 1):
                x, y = cx + k * s * 0.18, cy + s * 0.3
                r = s * 0.05
                draw.line([x - r, y, x + r, y], fill=0, width=lw)
                draw.line([x, y - r, x, y + r], fill=0, width=lw)
        elif art == "gewitter":
            draw.line([cx + s * 0.04, cy + s * 0.18, cx - s * 0.06, cy + s * 0.32,
                       cx + s * 0.04, cy + s * 0.32, cx - s * 0.08, cy + s * 0.46], fill=0, width=lw)


def hole_wetter_brightsky(lat, lon):
    """Ausweichquelle: Bright Sky (Daten des Deutschen Wetterdienstes), ohne Schluessel."""
    import requests
    from collections import Counter
    heute = dt.datetime.now(TZ).date()
    r = requests.get("https://api.brightsky.dev/current_weather",
                     params={"lat": lat, "lon": lon, "tz": "Europe/Berlin"}, timeout=20)
    r.raise_for_status()
    jetzt = r.json()["weather"]
    r = requests.get("https://api.brightsky.dev/weather",
                     params={"lat": lat, "lon": lon, "tz": "Europe/Berlin", "date": heute.isoformat(),
                             "last_date": (heute + dt.timedelta(days=8)).isoformat()}, timeout=20)
    r.raise_for_status()
    stunden = {}
    for h in r.json()["weather"]:
        zeit = dt.datetime.fromisoformat(h["timestamp"]).astimezone(TZ)
        stunden.setdefault(zeit.date(), []).append((zeit.hour, h))

    def art_aus(icons):
        zahl = Counter(icons)
        if zahl["thunderstorm"] or zahl["hail"]:
            return 95
        if zahl["snow"] + zahl["sleet"] >= 2:
            return 71
        if zahl["rain"] >= 2:
            return 61
        rest = Counter({k: v for k, v in zahl.items() if k in
                        ("clear-day", "clear-night", "partly-cloudy-day", "partly-cloudy-night", "cloudy", "fog")})
        haeufig = rest.most_common(1)[0][0] if rest else "cloudy"
        return {"clear-day": 0, "clear-night": 0, "partly-cloudy-day": 2, "partly-cloudy-night": 2,
                "fog": 45}.get(haeufig, 3)

    tage = []
    for tag in sorted(stunden):
        werte = [h for _, h in stunden[tag]]
        temps = [h["temperature"] for h in werte if h.get("temperature") is not None]
        if not temps:
            continue
        tagsueber = [h.get("icon") for st, h in stunden[tag] if 8 <= st <= 20] or [h.get("icon") for h in werte]
        regen = [h.get("precipitation_probability") for h in werte if h.get("precipitation_probability") is not None]
        tage.append({"datum": tag, "code": art_aus(tagsueber), "min": min(temps), "max": max(temps),
                     "regen": max(regen) if regen else None})
    jetzt_code = art_aus([jetzt.get("icon")] * 2)
    return {"temp": jetzt.get("temperature"), "code": jetzt_code, "tage": tage[:8]}


# --- Kalender ---------------------------------------------------------------

TERMIN_DIAGNOSE = []

def hole_termine(urls, start, ende):
    import icalendar
    import recurring_ical_events
    import requests
    termine = []
    for url in urls:
        url = url.strip()
        if not url:
            continue
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://"):]
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        cal = icalendar.Calendar.from_ical(r.content)
        for komp in cal.walk("VEVENT"):
            TERMIN_DIAGNOSE.append(" | ".join(str(x) for x in (
                komp.get("SUMMARY"), komp.get("DTSTART").dt if komp.get("DTSTART") else "",
                komp.get("RRULE").to_ical().decode() if komp.get("RRULE") else "",
                "EXDATE" if komp.get("EXDATE") else "",
                "RECURRENCE-ID " + str(komp.get("RECURRENCE-ID").dt) if komp.get("RECURRENCE-ID") else "",
                komp.get("STATUS") or "", komp.get("LAST-MODIFIED").dt if komp.get("LAST-MODIFIED") else "")))
        for ev in recurring_ical_events.of(cal).between(start, ende):
            if str(ev.get("STATUS", "")).upper() == "CANCELLED":
                continue  # abgesagte Termine nicht anzeigen
            a = ev.get("DTSTART").dt
            e = ev.get("DTEND").dt if ev.get("DTEND") else None
            ganztag = not isinstance(a, dt.datetime)
            if ganztag:
                e = e or a + dt.timedelta(days=1)
                tag = a
                while tag < e:
                    if start.date() <= tag < ende.date():
                        termine.append({"tag": tag, "zeit": None, "titel": str(ev.get("SUMMARY", "Termin"))})
                    tag += dt.timedelta(days=1)
            else:
                if a.tzinfo is None:
                    a = a.replace(tzinfo=TZ)
                a = a.astimezone(TZ)
                termine.append({"tag": a.date(), "zeit": a, "titel": str(ev.get("SUMMARY", "Termin"))})
    termine.sort(key=lambda t: (t["tag"], t["zeit"] is not None, t["zeit"] or dt.datetime.min.replace(tzinfo=TZ), t["titel"]))
    return termine


# --- Nachrichten (tagesschau.de) ---------------------------------------------

NACHRICHTEN_QUELLEN = [
    ("tagesschau", ["https://www.tagesschau.de/index~rss2.xml", "https://www.tagesschau.de/xml/rss2"]),
    ("DLF", ["https://www.deutschlandfunk.de/die-nachrichten.353.de.rss",
             "https://www.deutschlandfunk.de/nachrichten-100.rss"]),
    ("ZEIT", ["https://newsfeed.zeit.de/index"]),
]
SENDUNGEN = ("tagesschau", "tagesthemen", "nachtmagazin", "mittagsmagazin", "podcast", "was jetzt?")


def hole_feed(urls, anzahl):
    """Titel aus dem ersten erreichbaren RSS-Feed der Liste."""
    import requests
    import xml.etree.ElementTree as ET
    for url in urls:
        try:
            r = requests.get(url, timeout=20, headers={"User-Agent": "kindle-wandkalender"})
            r.raise_for_status()
            titel = []
            for item in ET.fromstring(r.content).iter("item"):
                t = " ".join((item.findtext("title") or "").split())
                if not t or t.lower().startswith(SENDUNGEN):
                    continue  # Sendungen und Podcasts, keine Schlagzeilen
                if t not in titel:
                    titel.append(t)
                if len(titel) >= anzahl:
                    break
            if titel:
                return titel
        except Exception as e:
            print("Nachrichten nicht verfuegbar:", url, e, file=sys.stderr)
    return []


def stichworte(text):
    import re
    return {w for w in re.findall(r"[a-zäöüß]+", text.lower()) if len(w) >= 5}


def hole_schlagzeilen(anzahl=3):
    """Je eine Schlagzeile pro Quelle (tagesschau, Deutschlandfunk, ZEIT), moeglichst zu verschiedenen Themen."""
    vorrat = [(name, hole_feed(urls, 10)) for name, urls in NACHRICHTEN_QUELLEN]
    ergebnis, themen = [], []

    def neues_thema(titel):
        w = stichworte(titel)
        return all(len(w & t) < 2 for t in themen)

    for runde in range(10):
        for name, titel in vorrat:
            if len(ergebnis) >= anzahl:
                return ergebnis
            schon = [n for n, _ in ergebnis].count(name)
            if schon > runde:
                continue
            for kandidat in titel:
                if neues_thema(kandidat):
                    ergebnis.append((name, kandidat))
                    themen.append(stichworte(kandidat))
                    break
    return ergebnis


def umbrechen(draw, text, f, breite, max_zeilen=2):
    woerter, zeilen, zeile = text.split(), [], ""
    for w in woerter:
        probe = (zeile + " " + w).strip()
        if draw.textlength(probe, font=f) <= breite:
            zeile = probe
        else:
            if zeile:
                zeilen.append(zeile)
            zeile = w
    if zeile:
        zeilen.append(zeile)
    if len(zeilen) > max_zeilen:
        zeilen = zeilen[:max_zeilen]
        zeilen[-1] = kuerze(draw, zeilen[-1] + " …", f, breite)
    return zeilen


def zeichne_nachrichten(d, titel, y, rand):
    """Schlagzeilen mit Quellenkuerzel, gibt die neue y-Position zurueck."""
    d.line([rand, y, W - rand, y], fill=0, width=2)
    y += 12
    f = font(18, True)
    f_quelle = font(12, True)
    einzug = 96
    for quelle, t in titel:
        d.text((rand, y + 4), quelle, font=f_quelle, fill=90)
        zeilen = umbrechen(d, t, f, W - 2 * rand - einzug, max_zeilen=2)
        for z in zeilen:
            d.text((rand + einzug, y), z, font=f, fill=0)
            y += 23
        y += 7
    return y + 3


# --- Victron VRM ------------------------------------------------------------

def hole_vrm(token, anlage):
    """Aktuelle Werte der Victron-Anlage ueber die VRM-Schnittstelle (nur lesen)."""
    import requests
    kopf = {"X-Authorization": "Token " + token}
    basis = "https://vrmapi.victronenergy.com/v2/installations/" + str(anlage)
    r = requests.get(basis + "/diagnostics", params={"count": 1000}, headers=kopf, timeout=30)
    r.raise_for_status()
    pfade, codes = {}, {}
    for rec in r.json().get("records", []):
        wert = rec.get("rawValue")
        try:
            wert = float(wert)
        except (TypeError, ValueError):
            continue
        if rec.get("dbusPath"):
            pfade.setdefault(rec["dbusPath"], wert)
        if rec.get("code"):
            codes.setdefault(rec["code"], wert)
    if os.environ.get("VRM_DEBUG") == "1":
        print("VRM-Pfade:", sorted(pfade)[:200])
        print("VRM-Codes:", sorted(codes)[:200])

    def summe(*namen):
        werte = [pfade[n] for n in namen if n in pfade]
        return sum(werte) if werte else None

    phasen = ("L1", "L2", "L3")
    pv = [summe("/Dc/Pv/Power"),
          summe(*("/Ac/PvOnOutput/%s/Power" % l for l in phasen)),
          summe(*("/Ac/PvOnGrid/%s/Power" % l for l in phasen)),
          summe(*("/Ac/PvOnGenset/%s/Power" % l for l in phasen))]
    pv = [w for w in pv if w is not None]
    werte = {
        "soc": pfade.get("/Dc/Battery/Soc", codes.get("bs")),
        "akku_w": pfade.get("/Dc/Battery/Power"),
        "pv_w": sum(pv) if pv else codes.get("Pdc"),
        "verbrauch_w": summe(*("/Ac/Consumption/%s/Power" % l for l in phasen)),
        "netz_w": summe(*("/Ac/Grid/%s/Power" % l for l in phasen)),
        "eingang_w": summe(*("/Ac/ActiveIn/%s/P" % l for l in phasen)),
        "pv_heute_kwh": None,
        "akku_v": pfade.get("/Dc/Battery/Voltage", codes.get("bv")),
        "akku_temp": pfade.get("/Dc/Battery/Temperature"),
        "restzeit_s": pfade.get("/Dc/Battery/TimeToGo"),
        "dc_w": pfade.get("/Dc/System/Power"),
    }
    try:
        mitternacht = dt.datetime.combine(dt.datetime.now(TZ).date(), dt.time.min, TZ)
        r = requests.get(basis + "/stats", headers=kopf, timeout=30,
                         params={"type": "kwh", "interval": "days",
                                 "start": int(mitternacht.timestamp()), "end": int(dt.datetime.now(TZ).timestamp())})
        r.raise_for_status()
        summen = r.json().get("totals", {}) or {}
        teile = [summen.get(k) for k in ("Pb", "Pc", "Pg")]
        teile = [float(t) for t in teile if isinstance(t, (int, float))]
        werte["pv_heute_kwh"] = sum(teile) if teile else None
    except Exception as e:
        print("VRM-Tagesertrag nicht verfuegbar:", e, file=sys.stderr)
    return werte


def leistung(w):
    if w is None:
        return "–"
    w = abs(w)
    if w >= 1000:
        return f"{w / 1000:.1f} kW".replace(".", ",")
    return f"{round(w)} W"


def zeichne_vrm(d, vrm, y, rand):
    """Kacheln mit den Victron-Werten, gibt die neue y-Position zurueck."""
    d.line([rand, y, W - rand, y], fill=0, width=2)
    y += 14
    if not vrm:
        d.text((W / 2, y + 20), "Victron-Werte gerade nicht verfügbar", font=font(20), fill=0, anchor="ma")
        return y + 70
    kw, kh = (W - 2 * rand - 16) / 2, 100
    netz = vrm.get("netz_w")
    if netz is None:
        netz = vrm.get("eingang_w")
    netz_titel = "Landstrom"
    akku = vrm.get("akku_w")
    if akku is None or abs(akku) < 20:
        akku_zeile = ""
    elif akku > 0:
        akku_zeile = "lädt " + leistung(akku)
    else:
        akku_zeile = "entlädt " + leistung(akku)
        rest = vrm.get("restzeit_s")
        if rest:
            stunden = rest / 3600 if rest > 2000 else rest  # VRM liefert Stunden
            akku_zeile += f" · noch {round(stunden)} h"
    soc = vrm.get("soc")
    kacheln = [
        ("Akku", "–" if soc is None else f"{round(soc)} %", akku_zeile),
        ("Solar jetzt", leistung(vrm.get("pv_w")),
         "" if vrm.get("pv_heute_kwh") is None else f"heute {vrm['pv_heute_kwh']:.1f} kWh".replace(".", ",")),
        ("Verbraucher 230 V", leistung(vrm.get("verbrauch_w")),
         "" if vrm.get("dc_w") is None else "DC " + leistung(vrm.get("dc_w"))),
        (netz_titel, "aus" if netz is None or abs(netz) < 5 else leistung(netz), ""),
    ]
    for i, (titel, wert, zusatz) in enumerate(kacheln):
        x0 = rand + (i % 2) * (kw + 16)
        y0 = y + (i // 2) * (kh + 12)
        d.rounded_rectangle([x0, y0, x0 + kw, y0 + kh], radius=10, outline=0, width=2)
        d.text((x0 + 16, y0 + 10), titel, font=font(18), fill=60)
        d.text((x0 + 16, y0 + 34), wert, font=font(38, True), fill=0)
        if zusatz:
            d.text((x0 + 16, y0 + 76), zusatz, font=font(16), fill=60)
        if i == 0 and soc is not None:
            # kleiner Akku mit Fuellstand
            bx, by, bw, bh = x0 + kw - 58, y0 + 14, 40, 20
            d.rectangle([bx, by, bx + bw, by + bh], outline=0, width=2)
            d.rectangle([bx + bw + 1, by + 6, bx + bw + 5, by + bh - 6], fill=0)
            d.rectangle([bx + 3, by + 3, bx + 3 + (bw - 6) * max(0, min(100, soc)) / 100, by + bh - 3], fill=0)
    info = []
    if vrm.get("akku_v") is not None:
        info.append(f"Akku {vrm['akku_v']:.1f} V".replace(".", ","))
    if vrm.get("akku_temp") is not None:
        info.append(f"{round(vrm['akku_temp'])} °C")
    y += 2 * kh + 12
    if info:
        d.text((W / 2, y + 8), " · ".join(info), font=font(16), fill=60, anchor="ma")
        y += 26
    return y + 16


def vrm_symbol(d, art, x, y, g, soc=None):
    """Kleines Symbol (Hoehe g) mit linker oberer Ecke bei x, y; gibt die Breite zurueck."""
    lw = 2
    if art == "akku":
        b, h = g * 0.95, g * 0.6
        oy = y + (g - h) / 2
        d.rectangle([x, oy, x + b, oy + h], outline=0, width=lw)
        d.rectangle([x + b + 1, oy + h * 0.3, x + b + 3, oy + h * 0.7], fill=0)
        if soc is not None:
            d.rectangle([x + 3, oy + 3, x + 3 + (b - 6) * max(0, min(100, soc)) / 100, oy + h - 3], fill=0)
        return b + 4
    if art == "sonne":
        import math
        cx, cy, r = x + g / 2, y + g / 2, g * 0.2
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=0)
        for k in range(8):
            w = k * math.pi / 4
            d.line([cx + math.cos(w) * r * 1.5, cy + math.sin(w) * r * 1.5,
                    cx + math.cos(w) * r * 2.4, cy + math.sin(w) * r * 2.4], fill=0, width=lw)
        return g
    if art == "haus":
        m = x + g / 2
        d.polygon([(x, y + g * 0.45), (m, y + g * 0.05), (x + g, y + g * 0.45)], fill=0)
        d.rectangle([x + g * 0.15, y + g * 0.45, x + g * 0.85, y + g * 0.95], fill=0)
        d.rectangle([x + g * 0.42, y + g * 0.62, x + g * 0.58, y + g * 0.95], fill=255)
        return g
    if art == "stecker":
        d.rectangle([x + g * 0.15, y + g * 0.3, x + g * 0.85, y + g * 0.7], fill=0)
        d.rectangle([x + g * 0.85, y + g * 0.38, x + g * 1.05, y + g * 0.46], fill=0)
        d.rectangle([x + g * 0.85, y + g * 0.54, x + g * 1.05, y + g * 0.62], fill=0)
        d.line([x, y + g * 0.5, x + g * 0.15, y + g * 0.5], fill=0, width=lw)
        return g * 1.05
    return 0


def zeichne_vrm_zeile(d, vrm, y, rand):
    """Victron-Werte kompakt in einer Zeile mit Symbolen, gibt die neue y-Position zurueck."""
    d.line([rand, y, W - rand, y], fill=0, width=2)
    y += 10
    if not vrm:
        d.text((rand, y), "Victron-Werte gerade nicht verfügbar", font=font(16), fill=60)
        return y + 30
    soc = vrm.get("soc")
    akku = vrm.get("akku_w")
    akku_wert = "–" if soc is None else f"{round(soc)} %"
    if akku is not None and abs(akku) >= 20:
        akku_wert += (" +" if akku > 0 else " −") + leistung(akku)
    netz = vrm.get("netz_w")
    if netz is None:
        netz = vrm.get("eingang_w")
    teile = [("akku", akku_wert), ("sonne", leistung(vrm.get("pv_w"))),
             ("haus", leistung(vrm.get("verbrauch_w"))),
             ("stecker", "aus" if netz is None or abs(netz) < 5 else leistung(netz))]
    for groesse in (19, 18, 17, 16, 15, 14):
        f_w = font(groesse, True)
        g = groesse + 1
        breiten = [(g * 1.1 if art in ("akku", "stecker") else g) + 6 + d.textlength(w, font=f_w) for art, w in teile]
        luecke = (W - 2 * rand - sum(breiten)) / (len(teile) - 1)
        if luecke >= 14:
            break
    x = rand
    for art, w in teile:
        x += vrm_symbol(d, art, x, y + 1, g, soc if art == "akku" else None) + 6
        d.text((x, y), w, font=f_w, fill=0)
        x += d.textlength(w, font=f_w) + luecke
    return y + 30


# --- Zeichnen ---------------------------------------------------------------

def kuerze(draw, text, f, breite):
    if draw.textlength(text, font=f) <= breite:
        return text
    while text and draw.textlength(text + "…", font=f) > breite:
        text = text[:-1]
    return text + "…"


def zeichne(jetzt, wetter, termine, ort, tage, kalender=True, vrm=None, mit_vrm=False, nachrichten=None):
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    rand = 28

    # Kopf: Datum
    d.text((rand, 22), WOCHENTAGE[jetzt.weekday()], font=font(30), fill=0)
    d.text((rand, 58), f"{jetzt.day}. {MONATE[jetzt.month - 1]}", font=font(40, True), fill=0)

    # Wetter rechts oben
    if wetter:
        art, text = wetter_art(wetter["code"])
        zeichne_symbol(d, art, W - 200, 70, 80)
        temp = f"{round(wetter['temp'])}°"
        d.text((W - rand, 40), temp, font=font(54, True), fill=0, anchor="ra")
        heute = wetter["tage"][0]
        d.text((W - rand, 104), f"{round(heute['min'])}° / {round(heute['max'])}°", font=font(20), fill=60, anchor="ra")
        d.text((W - rand, 130), f"{text} · {ort}", font=font(17), fill=60, anchor="ra")

    y = 168
    if nachrichten:
        y = zeichne_nachrichten(d, nachrichten, y, rand)
    vrm_oben = None
    if mit_vrm:
        if not kalender:
            y = zeichne_vrm_zeile(d, vrm, y, rand)
            zeichne_wochenwetter(d, wetter, y, rand, max_tage=5)
            d.text((W / 2, H - 16), f"Aktualisiert {jetzt.strftime('%d.%m. %H:%M')}", font=font(13), fill=110, anchor="ms")
            return img
        vrm_oben = H - 34 - 40  # Victron-Zeile unten, Termine dazwischen
    if not kalender:
        zeichne_wochenwetter(d, wetter, y, rand)
        d.text((W / 2, H - 16), f"Aktualisiert {jetzt.strftime('%d.%m. %H:%M')}", font=font(13), fill=110, anchor="ms")
        return img

    # Vorschau naechste Tage
    d.line([rand, y, W - rand, y], fill=0, width=2)
    if wetter and not mit_vrm:
        spalten = wetter["tage"][1:4]
        sw = (W - 2 * rand) / len(spalten)
        for i, t in enumerate(spalten):
            cx = rand + sw * i + sw / 2
            d.text((cx, y + 12), WT_KURZ[t["datum"].weekday()], font=font(20, True), fill=0, anchor="ma")
            zeichne_symbol(d, wetter_art(t["code"])[0], cx, y + 70, 54)
            d.text((cx, y + 104), f"{round(t['min'])}° / {round(t['max'])}°", font=font(18), fill=0, anchor="ma")
            if t["regen"] is not None and t["regen"] >= 20:
                d.text((cx, y + 128), f"Regen {t['regen']} %", font=font(15), fill=80, anchor="ma")
        y += 156
        d.line([rand, y, W - rand, y], fill=0, width=2)

    # Termine
    y += 14
    unten = H - 40 if vrm_oben is None else vrm_oben - 4
    heute = jetzt.date()
    nach_tag = {}
    for t in termine:
        nach_tag.setdefault(t["tag"], []).append(t)
    if vrm_oben is None:
        f_tag, f_zeit, f_titel = font(21, True), font(20), font(20)
        zeilen_h, kopf_h = 29, 32
    else:
        f_tag, f_zeit, f_titel = font(18, True), font(18), font(18)
        zeilen_h, kopf_h = 25, 26
    for i in range(tage):
        tag = heute + dt.timedelta(days=i)
        liste = nach_tag.get(tag, [])
        if not liste and i > 1:
            continue
        if y + kopf_h + zeilen_h > unten:
            break
        if i == 0:
            kopf = "Heute"
        elif i == 1:
            kopf = "Morgen"
        else:
            kopf = f"{WOCHENTAGE[tag.weekday()]}, {tag.day}.{tag.month}."
        d.text((rand, y), kopf, font=f_tag, fill=0)
        y += kopf_h
        if not liste:
            d.text((rand + 16, y), "keine Termine", font=f_titel, fill=110)
            y += zeilen_h + 6
            continue
        for t in liste:
            if y + zeilen_h > unten:
                d.text((rand + 16, y - 4), "…", font=f_titel, fill=0)
                break
            if t["zeit"]:
                d.text((rand + 16, y), t["zeit"].strftime("%H:%M"), font=f_zeit, fill=0)
            else:
                d.rectangle([rand + 16, y + 4, rand + 76, y + 22], outline=0, width=2)
                d.text((rand + 46, y + 13), "ganztags", font=font(11, True), fill=0, anchor="mm")
            d.text((rand + 96, y), kuerze(d, t["titel"], f_titel, W - rand - 96 - rand), font=f_titel, fill=0)
            y += zeilen_h
        y += 8

    if vrm_oben is not None:
        zeichne_vrm_zeile(d, vrm, vrm_oben, rand)

    # Fusszeile
    d.text((W / 2, H - 16), f"Aktualisiert {jetzt.strftime('%d.%m. %H:%M')}", font=font(13), fill=110, anchor="ms")
    return img


def zeichne_wochenwetter(d, wetter, y, rand, max_tage=7):
    """Ohne Kalender: Wetter fuer die naechsten 7 Tage als Liste."""
    d.line([rand, y, W - rand, y], fill=0, width=2)
    if not wetter:
        d.text((W / 2, y + 60), "Wetter gerade nicht verfügbar", font=font(22), fill=0, anchor="ma")
        return
    platz = H - 50 - y - 10
    if platz < 3 * 58:
        # wenig Platz: drei Tage nebeneinander
        spalten = wetter["tage"][1:4]
        sw = (W - 2 * rand) / len(spalten)
        for i, t in enumerate(spalten):
            cx = rand + sw * i + sw / 2
            d.text((cx, y + 8), WT_KURZ[t["datum"].weekday()], font=font(19, True), fill=0, anchor="ma")
            zeichne_symbol(d, wetter_art(t["code"])[0], cx, y + 54, 46)
            d.text((cx, y + 84), f"{round(t['min'])}° / {round(t['max'])}°", font=font(18), fill=0, anchor="ma")
            if t["regen"] is not None and t["regen"] >= 20:
                d.text((cx, y + 106), f"Regen {t['regen']} %", font=font(14), fill=80, anchor="ma")
        return
    max_tage = max(1, min(max_tage, platz // 58))
    tage = wetter["tage"][1:1 + max_tage]
    zeile = min(84, platz // max(1, len(tage)))
    y += 8
    for t in tage:
        mitte = y + zeile / 2
        d.text((rand, mitte), WOCHENTAGE[t["datum"].weekday()], font=font(24, True), fill=0, anchor="lm")
        d.text((rand, mitte + 22), f"{t['datum'].day}.{t['datum'].month}.", font=font(15), fill=90, anchor="lm")
        zeichne_symbol(d, wetter_art(t["code"])[0], 270, mitte, min(58, zeile - 6))
        d.text((W - rand, mitte - 8), f"{round(t['min'])}° / {round(t['max'])}°", font=font(26, True), fill=0, anchor="rm")
        if t["regen"] is not None and t["regen"] >= 20:
            d.text((W - rand, mitte + 20), f"Regen {t['regen']} %", font=font(16), fill=80, anchor="rm")
        y += zeile
        d.line([rand, y, W - rand, y], fill=180, width=1)


def demo_daten(jetzt):
    h = jetzt.date()
    wetter = {"temp": 3.4, "code": 2, "tage": [
        {"datum": h, "code": 2, "min": -1, "max": 5, "regen": 10},
        {"datum": h + dt.timedelta(1), "code": 61, "min": 1, "max": 6, "regen": 70},
        {"datum": h + dt.timedelta(2), "code": 3, "min": 0, "max": 4, "regen": 20},
        {"datum": h + dt.timedelta(3), "code": 71, "min": -3, "max": 1, "regen": 60},
        {"datum": h + dt.timedelta(4), "code": 0, "min": -4, "max": 2, "regen": 0},
        {"datum": h + dt.timedelta(5), "code": 45, "min": -2, "max": 3, "regen": 10},
        {"datum": h + dt.timedelta(6), "code": 95, "min": 2, "max": 8, "regen": 80},
        {"datum": h + dt.timedelta(7), "code": 1, "min": 1, "max": 7, "regen": 30},
    ]}

    def z(tag, std, minute=0):
        return dt.datetime.combine(h + dt.timedelta(tag), dt.time(std, minute), TZ)
    termine = [
        {"tag": h, "zeit": None, "titel": "Weihnachtsmarkt mit den Kindern"},
        {"tag": h, "zeit": z(0, 10, 30), "titel": "Bäcker – Stollen abholen"},
        {"tag": h, "zeit": z(0, 15), "titel": "Kaffee bei Oma"},
        {"tag": h + dt.timedelta(1), "zeit": z(1, 11), "titel": "Nikolaus-Brunch"},
        {"tag": h + dt.timedelta(3), "zeit": z(3, 8, 15), "titel": "Zahnarzt"},
        {"tag": h + dt.timedelta(3), "zeit": z(3, 18, 30), "titel": "Elternabend Schule"},
        {"tag": h + dt.timedelta(5), "zeit": z(5, 19), "titel": "Chorprobe"},
    ]
    return wetter, termine


def main():
    jetzt = dt.datetime.now(TZ)
    ort = os.environ.get("ORT", "Berlin")
    tage = int(os.environ.get("TAGE", "7"))
    ausgabe = os.environ.get("AUSGABE", "out/dashboard.png")

    if os.environ.get("DEMO") == "1":
        wetter, termine = demo_daten(jetzt)
    else:
        wetter = None
        lat, lon = os.environ.get("LAT", "52.52"), os.environ.get("LON", "13.40")
        for quelle in (hole_wetter, hole_wetter_brightsky):
            try:
                wetter = quelle(lat, lon)
                print("Wetter von", quelle.__name__)
                break
            except Exception as e:  # Wetter darf fehlen, Kalender trotzdem zeigen
                print("Wetter nicht verfuegbar:", quelle.__name__, e, file=sys.stderr)
        start = dt.datetime.combine(jetzt.date(), dt.time.min, TZ)
        urls = os.environ.get("ICAL_URLS", "").split()
        termine = hole_termine(urls, start, start + dt.timedelta(days=tage)) if urls else []

    kalender = bool(os.environ.get("ICAL_URLS", "").split()) or os.environ.get("DEMO") == "1"
    vrm, mit_vrm = None, bool(os.environ.get("VRM_TOKEN"))
    if os.environ.get("DEMO_VRM") == "1":
        vrm, mit_vrm = {"soc": 80.8, "akku_w": -187, "pv_w": 0, "verbrauch_w": 211, "netz_w": None,
                        "pv_heute_kwh": 1.3, "akku_v": 26.04, "akku_temp": 6, "restzeit_s": 286848,
                        "dc_w": 92}, True
    elif mit_vrm:
        try:
            vrm = hole_vrm(os.environ["VRM_TOKEN"], os.environ.get("VRM_ANLAGE", "156732"))
            print("VRM-Werte:", vrm)
        except Exception as e:
            print("VRM nicht verfuegbar:", e, file=sys.stderr)
    nachrichten = None
    if os.environ.get("DEMO_NEWS") == "1":
        nachrichten = [("tagesschau", "Bundestag beschließt Haushalt für das kommende Jahr nach langer Debatte"),
                       ("DLF", "Wintereinbruch: Glätte und Schnee im Norden erwartet"),
                       ("ZEIT", "EU-Gipfel berät über neue Energiepartnerschaften")]
    elif os.environ.get("NACHRICHTEN", "1") != "0":
        nachrichten = hole_schlagzeilen(int(os.environ.get("NACHRICHTEN_ANZAHL", "3")))
    img = zeichne(jetzt, wetter, termine, ort, tage, kalender, vrm, mit_vrm, nachrichten)
    os.makedirs(os.path.dirname(ausgabe) or ".", exist_ok=True)
    img.save(ausgabe, optimize=True)
    if os.environ.get("TERMIN_DIAGNOSE") == "1":
        with open(os.path.splitext(ausgabe)[0] + "-termine.txt", "w") as f:
            f.write("\n".join(TERMIN_DIAGNOSE))
    print("gespeichert:", ausgabe)


if __name__ == "__main__":
    main()
