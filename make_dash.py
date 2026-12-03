#!/usr/bin/env python3
"""Generates a 600x800 8-bit grayscale PNG dashboard for a Kindle (KT2).

Usage:
  python3 make_dash.py out.png            # live weather from meteo.lt (no API key)
  python3 make_dash.py out.png --demo     # sample data, no network
  add --no-clock for static hosting (no big clock, shows "updated" time)
Requires: Pillow.  Fonts: DejaVu Sans (change FONT_* paths if needed).
"""
import json
import os
import sys
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

W, H = 600, 800
TZ = ZoneInfo("Europe/Vilnius")
LAT, LON = 54.6872, 25.2797  # Vilnius
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/tmp/fonts"]
FONT_URL = ("https://raw.githubusercontent.com/matplotlib/matplotlib/main/"
            "lib/matplotlib/mpl-data/fonts/ttf/")


def _font_path(name):
    """System DejaVu if present, otherwise download once into /tmp (serverless)."""
    for dd in FONT_DIRS:
        p = os.path.join(dd, name)
        if os.path.exists(p):
            return p
    os.makedirs("/tmp/fonts", exist_ok=True)
    p = os.path.join("/tmp/fonts", name)
    urllib.request.urlretrieve(FONT_URL + name, p)
    return p


FONT = _font_path("DejaVuSans.ttf")
FONT_B = _font_path("DejaVuSans-Bold.ttf")

WEEKDAYS = ["Pirmadienis", "Antradienis", "Trečiadienis", "Ketvirtadienis",
            "Penktadienis", "Šeštadienis", "Sekmadienis"]
WEEKDAYS_SHORT = ["Pr", "An", "Tr", "Kt", "Pn", "Št", "Sk"]
MONTHS = ["sausio", "vasario", "kovo", "balandžio", "gegužės", "birželio",
          "liepos", "rugpjūčio", "rugsėjo", "spalio", "lapkričio", "gruodžio"]


# Weather source: Lithuanian Hydrometeorological Service (LHMT), https://api.meteo.lt
import math
from datetime import timedelta, timezone

API = "https://api.meteo.lt/v1"
PLACE = "vilnius"
STATION = "vilniaus-ams"
UA = {"User-Agent": "vaizdas3-kindle-dashboard/1.0"}
OBS_MAX_AGE = timedelta(hours=3)

# meteo.lt conditionCode -> (Lithuanian text, icon kind)
COND = {
    "clear": ("Giedra", "sun"),
    "partly-cloudy": ("Mažai debesuota", "partly"),
    "variable-cloudiness": ("Mažai debesuota", "partly"),
    "cloudy-with-sunny-intervals": ("Su pragiedruliais", "partly"),
    "cloudy": ("Debesuota", "cloud"),
    "light-rain": ("Nedidelis lietus", "rain"),
    "light-rain-at-times": ("Protarpiais lietus", "rain"),
    "rain": ("Lietus", "rain"),
    "rain-at-times": ("Protarpiais lietus", "rain"),
    "rain-showers": ("Liūtys", "rain"),
    "heavy-rain": ("Smarkus lietus", "rain"),
    "freezing-rain": ("Lijundra", "rain"),
    "thunder": ("Perkūnija", "storm"),
    "isolated-thunderstorms": ("Perkūnija", "storm"),
    "thunderstorms": ("Perkūnija", "storm"),
    "heavy-rain-with-thunderstorms": ("Perkūnija", "storm"),
    "squall": ("Škvalas", "storm"),
    "light-sleet": ("Šlapdriba", "snow"),
    "sleet": ("Šlapdriba", "snow"),
    "sleet-showers": ("Šlapdriba", "snow"),
    "sleet-at-times": ("Šlapdriba", "snow"),
    "hail": ("Kruša", "snow"),
    "light-snow": ("Nedidelis sniegas", "snow"),
    "light-snow-at-times": ("Protarpiais sniegas", "snow"),
    "snow": ("Sniegas", "snow"),
    "snow-at-times": ("Protarpiais sniegas", "snow"),
    "snow-showers": ("Sninga", "snow"),
    "heavy-snow": ("Smarkus sniegas", "snow"),
    "snowstorm": ("Pūga", "snow"),
    "fog": ("Rūkas", "fog"),
}
# when picking a day's representative condition, ties go to the more severe one
SEVERITY = ["clear", "partly-cloudy", "variable-cloudiness", "cloudy-with-sunny-intervals",
            "cloudy", "fog", "light-snow", "light-snow-at-times", "snow-at-times",
            "snow-showers", "snow", "heavy-snow", "snowstorm", "hail", "light-sleet",
            "sleet-at-times", "sleet-showers", "sleet", "freezing-rain", "light-rain",
            "light-rain-at-times", "rain-at-times", "rain-showers", "rain", "heavy-rain",
            "thunder", "isolated-thunderstorms", "thunderstorms",
            "heavy-rain-with-thunderstorms", "squall"]


def cond(code):
    return COND.get(code, ("—", "cloud"))


def _get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.load(r)


def _utc(s):
    """'2026-12-03 02:00:00' (UTC) -> aware datetime in Vilnius time."""
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone(TZ)


def fmt_t(t):
    r = round(t)
    return "0°" if r == 0 else f"{r:+d}°"


def sun_times(d):
    """Sunrise / sunset (local datetimes) for date d at LAT/LON (NOAA approximation)."""
    n = d.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g)
           - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
           - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    lat = math.radians(LAT)
    x = math.cos(math.radians(90.833)) / (math.cos(lat) * math.cos(dec)) - math.tan(lat) * math.tan(dec)
    ha = math.degrees(math.acos(max(-1.0, min(1.0, x))))
    base = datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
    out = []
    for m in (720 - 4 * (LON + ha) - eqt, 720 - 4 * (LON - ha) - eqt):
        out.append((base + timedelta(minutes=m)).astimezone(TZ))
    return out


def build(fc, obs, now):
    """meteo.lt forecast (+ latest station observations) -> structure used by render()."""
    rows = []
    for e in fc["forecastTimestamps"]:
        if e.get("airTemperature") is None:
            continue
        rows.append((_utc(e["forecastTimeUtc"]), e))
    rows.sort(key=lambda r: r[0])
    if not rows:
        raise RuntimeError("empty forecast")

    # nearest forecast entry to "now" (used as fallback for the current block)
    near = min(rows, key=lambda r: abs(r[0] - now))[1]

    cur = None
    if obs and obs.get("observations"):
        o = sorted(obs["observations"], key=lambda x: x["observationTimeUtc"])[-1]
        if o.get("airTemperature") is not None and now - _utc(o["observationTimeUtc"]) <= OBS_MAX_AGE:
            cur = {"temp": o["airTemperature"],
                   "feels": o.get("feelsLikeTemperature") if o.get("feelsLikeTemperature") is not None else o["airTemperature"],
                   "wind": (o.get("windSpeed") or 0) * 3.6,
                   "cond": cond(o.get("conditionCode") or near.get("conditionCode"))}
    if cur is None:
        cur = {"temp": near["airTemperature"],
               "feels": near["feelsLikeTemperature"] if near.get("feelsLikeTemperature") is not None else near["airTemperature"],
               "wind": (near.get("windSpeed") or 0) * 3.6,
               "cond": cond(near.get("conditionCode"))}

    start = now.replace(minute=0, second=0, microsecond=0)
    hourly = [(t, e["airTemperature"], e.get("totalPrecipitation") or 0.0)
              for t, e in rows if t >= start][:12]

    daily = []
    for k in (1, 2, 3):
        day = (now + timedelta(days=k)).date()
        es = [(t, e) for t, e in rows if t.date() == day]
        if not es:
            daily.append((day, None, None, cond(None)))
            continue
        temps = [e["airTemperature"] for _, e in es]
        pool = [e.get("conditionCode") for t, e in es if 8 <= t.hour <= 20 and e.get("conditionCode")]
        pool = pool or [e.get("conditionCode") for _, e in es if e.get("conditionCode")]
        code = None
        if pool:
            code = max(set(pool), key=lambda c: (pool.count(c), SEVERITY.index(c) if c in SEVERITY else -1))
        daily.append((day, max(temps), min(temps), cond(code)))

    sr, ss = sun_times(now.date())
    return {"current": cur, "hourly": hourly, "daily": daily,
            "sun": (sr.strftime("%H:%M"), ss.strftime("%H:%M"))}


def fetch_weather():
    fc = _get(f"{API}/places/{PLACE}/forecasts/long-term")
    try:
        obs = _get(f"{API}/stations/{STATION}/observations/latest")
    except Exception:
        obs = None
    return build(fc, obs, datetime.now(TZ))


DEMO_NOW = datetime(2026, 12, 3, 7, 40, tzinfo=TZ)


def demo_weather():
    """Synthetic data in the same shape as the meteo.lt API responses."""
    t0 = datetime(2026, 12, 3, 2, 0)
    stamps, t = [], t0
    while t <= datetime(2026, 12, 10, 0, 0):
        stamps.append(t)
        if t < datetime(2026, 12, 5, 6, 0):
            t += timedelta(hours=1)
        elif t < datetime(2026, 12, 8, 12, 0):
            t += timedelta(hours=3)
        else:
            t += timedelta(hours=6)
    codes = ["cloudy", "cloudy", "light-snow", "snow", "cloudy-with-sunny-intervals", "clear",
             "light-rain", "rain", "cloudy"]
    fcs = []
    for i, s in enumerate(stamps):
        h = (i % 24)
        fcs.append({"forecastTimeUtc": s.strftime("%Y-%m-%d %H:%M:%S"),
                    "airTemperature": round(-2 + 3.0 * math.sin(i / 7.0) - 0.04 * i, 1),
                    "feelsLikeTemperature": round(-6 + 3.0 * math.sin(i / 7.0), 1),
                    "windSpeed": 3 + (i % 4), "conditionCode": codes[(i // 5) % len(codes)],
                    "totalPrecipitation": [0, 0, 0.2, 0.6, 1.4, 0.3, 0, 0][i % 8] if (i // 5) % 3 else 0})
    obs = {"observations": [
        {"observationTimeUtc": (datetime(2026, 12, 2, 6, 0) + timedelta(hours=j)).strftime("%Y-%m-%d %H:%M:%S"),
         "airTemperature": -3.2 + 0.05 * j, "feelsLikeTemperature": -7.5, "windSpeed": 3.3,
         "conditionCode": "cloudy"} for j in range(24)]}
    return build({"forecastTimestamps": fcs}, obs, DEMO_NOW)


def icon(d, kind, cx, cy, s):
    """Very simple monochrome weather icons, size ~ s."""
    k = 0
    if kind in ("sun", "partly"):
        r = s // 4
        ox, oy = (-s // 6, -s // 6) if kind == "partly" else (0, 0)
        d.ellipse([cx + ox - r, cy + oy - r, cx + ox + r, cy + oy + r], outline=k, width=4)
        if kind == "sun":
            import math
            for a in range(0, 360, 45):
                x1 = cx + (r + 6) * math.cos(math.radians(a))
                y1 = cy + (r + 6) * math.sin(math.radians(a))
                x2 = cx + (r + 16) * math.cos(math.radians(a))
                y2 = cy + (r + 16) * math.sin(math.radians(a))
                d.line([x1, y1, x2, y2], fill=k, width=3)
    if kind in ("cloud", "partly", "rain", "snow", "storm", "fog"):
        oy = s // 10 if kind != "partly" else s // 6
        ox = 0 if kind != "partly" else s // 8
        def shape(draw, grow, fill):
            g = grow
            draw.ellipse([cx - s // 3 + ox - g, cy - s // 12 + oy - g, cx - s // 12 + ox + g, cy + s // 5 + oy + g], fill=fill)
            draw.ellipse([cx - s // 5 + ox - g, cy - s // 4 + oy - g, cx + s // 8 + ox + g, cy + s // 8 + oy + g], fill=fill)
            draw.ellipse([cx - s // 24 + ox - g, cy - s // 5 + oy - g, cx + s // 3 + ox + g, cy + s // 6 + oy + g], fill=fill)
            draw.rounded_rectangle([cx - s // 4 + ox - g, cy - s // 20 + oy - g, cx + s // 4 + ox + g, cy + s // 5 + oy + g], radius=s // 10, fill=fill)
        shape(d, 3, k)      # black outline silhouette
        shape(d, -1, 255)   # white inside
    if kind in ("rain", "storm"):
        for dx in (-s // 6, 0, s // 6):
            d.line([cx + dx, cy + s // 3 + 6, cx + dx - 6, cy + s // 2 + 6], fill=k, width=3)
    if kind == "snow":
        for dx in (-s // 6, 0, s // 6):
            d.ellipse([cx + dx - 3, cy + s // 3 + 8, cx + dx + 3, cy + s // 3 + 14], fill=k)
    if kind == "fog":
        for i in range(3):
            d.line([cx - s // 3, cy + s // 3 + i * 8, cx + s // 3, cy + s // 3 + i * 8], fill=k, width=3)


def center(d, text, y, font, fill=0, x0=0, x1=W):
    w = d.textlength(text, font=font)
    d.text((x0 + (x1 - x0 - w) / 2, y), text, font=font, fill=fill)


def fit(f, text, size, maxw, bold=False, minsize=13):
    """Largest font (<= size) whose rendering of text fits within maxw pixels."""
    while size > minsize:
        fnt = f(size, bold)
        if fnt.getlength(text) <= maxw:
            return fnt
        size -= 1
    return f(minsize, bold)


def draw_hourly(d, f, rows, y0):
    """Temperature line + precipitation (mm) bars for the next hours."""
    x_l, x_r = 40, W - 40
    n = len(rows)
    step = (x_r - x_l) / max(n - 1, 1)
    xs = [x_l + i * step for i in range(n)]
    temps = [r[1] for r in rows]
    tmin, tmax = min(temps), max(temps)
    span = max(tmax - tmin, 2.0)
    ty0, ty1 = y0 + 64, y0 + 112        # temperature band (top..bottom)
    ys = [ty1 - (t - tmin) / span * (ty1 - ty0) for t in temps]

    center(d, "Linija – temperatūra, stulpeliai – krituliai (mm)", y0, f(18))

    base, maxh = y0 + 164, 40
    bw = 28
    full_mm = 2.0                       # bar is full at this many mm
    for x, (_, _, mm) in zip(xs, rows):
        h = int(min(mm / full_mm, 1.0) * maxh)
        if mm > 0 and h < 2:
            h = 2
        d.rectangle([x - bw // 2, base - maxh, x + bw // 2, base], outline=190)
        if h > 0:
            d.rectangle([x - bw // 2, base - h, x + bw // 2, base], fill=60)
    d.line([x_l - 14, base, x_r + 14, base], fill=0, width=2)

    d.line(list(zip(xs, ys)), fill=0, width=4)
    for x, y in zip(xs, ys):
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=0)
    for i, (x, y, t) in enumerate(zip(xs, ys, temps)):
        if i % 2 == 0:
            txt = fmt_t(t)
            w = d.textlength(txt, font=f(22, True))
            d.text((x - w / 2, y - 33), txt, font=f(22, True), fill=0)

    for i, (x, (t, _, mm)) in enumerate(zip(xs, rows)):
        lab = f"{t.hour:02d}"
        w = d.textlength(lab, font=f(20, True))
        d.text((x - w / 2, base + 4), lab, font=f(20, True), fill=0)
        if i % 2 == 0 and mm >= 0.1:
            pt = f"{mm:.1f}"
            w = d.textlength(pt, font=f(16))
            d.text((x - w / 2, base + 28), pt, font=f(16), fill=0)


def render(data, now, clock=True):
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    f = lambda sz, b=False: ImageFont.truetype(FONT_B if b else FONT, sz)

    # Header: big day number on the left, weekday / month / update time on the right
    day_txt = str(now.day) if not clock else now.strftime("%H:%M")
    big = f(150, True)
    d.text((34, 1), day_txt, font=big, fill=0)
    xr = 34 + int(d.textlength(day_txt, font=big)) + 34
    d.text((xr, 14), WEEKDAYS[now.weekday()], font=f(40, True), fill=0)
    d.text((xr, 70), f"{now.year} m.", font=f(30), fill=0)
    d.text((xr, 104), MONTHS[now.month - 1], font=f(30), fill=0)
    d.text((xr, 142), f"atnaujinta {now.strftime('%H:%M')}", font=f(20), fill=0)
    d.line([30, 174, W - 30, 174], fill=0, width=3)

    # Current weather
    cur = data["current"]
    text, kind = cur["cond"]
    icon(d, kind, 100, 250, 130)
    d.text((196, 178), fmt_t(cur["temp"]), font=f(104, True), fill=0)
    d.text((200, 296), text, font=fit(f, text, 34, W - 200 - 30), fill=0)
    center(d, f"Jaučiasi {fmt_t(cur['feels'])}   ·   vėjas {cur['wind']:.0f} km/h", 340, f(26, True))
    d.line([30, 382, W - 30, 382], fill=0, width=3)

    # Hourly forecast
    draw_hourly(d, f, data["hourly"], 392)
    d.line([30, 608, W - 30, 608], fill=0, width=3)

    # 3-day forecast
    colw = (W - 60) // 3
    for i, (day, tmax, tmin, (t, k)) in enumerate(data["daily"]):
        x0 = 30 + i * colw
        x1 = x0 + colw
        center(d, WEEKDAYS_SHORT[day.weekday()] + f" {day.day}", 612, f(26, True), x0=x0, x1=x1)
        icon(d, k, (x0 + x1) // 2, 674, 56)
        temps = "—" if tmax is None else f"{fmt_t(tmax)} / {fmt_t(tmin)}"
        center(d, temps, 712, f(24, True), x0=x0, x1=x1)
        center(d, t, 742, fit(f, t, 19, colw - 8), x0=x0, x1=x1)

    d.line([30, 771, W - 30, 771], fill=0, width=3)
    sr, ss = data["sun"]
    src = "Šaltinis: LHMT"
    sf = f(15)
    sw = d.textlength(src, font=sf)
    d.text((W - 30 - sw, 782), src, font=sf, fill=0)
    d.text((30, 775), f"Saulėtekis {sr}  ·  Saulėlydis {ss}",
           font=fit(f, f"Saulėtekis {sr}  ·  Saulėlydis {ss}", 20, W - 60 - sw - 14), fill=0)
    return img


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "dash.png"
    demo = "--demo" in sys.argv
    now = datetime.now(TZ)
    if demo:
        now = DEMO_NOW
        data = demo_weather()
    else:
        data = fetch_weather()
    img = render(data, now, clock="--no-clock" not in sys.argv)
    img.save(out, "PNG", optimize=True)  # mode L, 8-bit gray, no alpha
    print(f"wrote {out} ({img.size[0]}x{img.size[1]}, {img.mode})")


if __name__ == "__main__":
    main()
