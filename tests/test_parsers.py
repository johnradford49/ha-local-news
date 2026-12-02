import importlib.util, sys, json

spec = importlib.util.spec_from_file_location(
    "api", str(__import__("pathlib").Path(__file__).resolve().parents[1] / "custom_components") + "/local_news/api.py")
api = importlib.util.module_from_spec(spec); spec.loader.exec_module(api)

news = """<rss><channel>
<item><title>Bridge closes for repairs - Bath Chronicle</title><link>https://a</link>
<pubDate>Mon, 30 Nov 2026 09:00:00 GMT</pubDate><source url="x">Bath Chronicle</source></item>
<item><title>Council approves new park - Somerset Live</title><link>https://b</link>
<pubDate>Tue, 01 Dec 2026 10:00:00 GMT</pubDate><source url="y">Somerset Live</source></item>
<item><title>Council approves new park - Somerset Live</title><link>https://c</link>
<pubDate>Tue, 01 Dec 2026 10:00:00 GMT</pubDate><source url="y">Somerset Live</source></item>
</channel></rss>"""
n = api.parse_news_rss(news)
assert len(n) == 2 and n[0]["title"] == "Council approves new park" and n[0]["source"] == "Somerset Live", n

mo = """<rss><channel>
<item><title>Yellow warning of rain affecting London &amp; South East England</title>
<description>Heavy rain may cause flooding</description><link>https://mo/1</link>
<pubDate>Tue, 01 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Amber warning of wind affecting London &amp; South East England</title>
<description>Strong winds</description><link>https://mo/2</link></item>
</channel></rss>"""
w = api.parse_metoffice_rss(mo)
assert w[0]["level"] == "amber" and w[0]["type"] == "wind" and w[1]["type"] == "rain", w

fl = {"items": [
  {"severity": "Flood alert", "severityLevel": 3, "description": "River Avon at Bath", "floodAreaID": "112WAFTUBA", "floodArea": {"riverOrSea": "River Avon"}, "message": " Levels rising ", "timeRaised": "2026-12-01T08:00:00"},
  {"severity": "Flood warning", "severityLevel": 2, "description": "Keynsham", "floodAreaID": "X"},
  {"severity": "Warning no longer in force", "severityLevel": 4, "description": "Old"}]}
f = api.parse_floods(fl)
assert len(f) == 2 and f[0]["severity_level"] == 2 and f[1]["message"] == "Levels rising", f

lat, lon = 51.38, -2.36
tt = {"incidents": [
  {"geometry": {"type": "LineString", "coordinates": [[-2.35, 51.381], [-2.34, 51.382]]},
   "properties": {"iconCategory": 8, "magnitudeOfDelay": 4, "roadNumbers": ["A36"], "from": "Bath", "to": "Bathampton", "events": [{"description": "Closed"}]}},
  {"geometry": {"type": "Point", "coordinates": [-2.37, 51.39]},
   "properties": {"iconCategory": 6, "magnitudeOfDelay": 3, "delay": 600, "roadNumbers": ["A4"]}},
  {"geometry": {"type": "Point", "coordinates": [-1.0, 51.0]},
   "properties": {"iconCategory": 1, "magnitudeOfDelay": 3}}]}
t = api.parse_tomtom(tt, lat, lon, 10)
assert len(t) == 2 and t[0]["title"] == "Traffic jam on A4" and t[0]["delay_minutes"] == 10, t
assert t[1]["title"] == "Road closed on A36 (Bath → Bathampton)", t

tfl = [{"name": "Central", "modeName": "tube", "lineStatuses": [{"statusSeverity": 6, "statusSeverityDescription": "Severe Delays", "reason": "Signal failure"}]},
       {"name": "Victoria", "lineStatuses": [{"statusSeverity": 10, "statusSeverityDescription": "Good Service"}]}]
assert [x["title"] for x in api.parse_tfl(tfl)] == ["Central: Severe Delays"]

tm = {"_embedded": {"events": [{"name": "Gig", "url": "https://tm", "distance": 2.3,
  "dates": {"start": {"localDate": "2026-12-05", "localTime": "19:30:00"}},
  "classifications": [{"segment": {"name": "Music"}, "genre": {"name": "Rock"}}],
  "_embedded": {"venues": [{"name": "Forum", "city": {"name": "Bath"}}]}}]}}
e = api.parse_ticketmaster(tm)
assert e[0]["time"] == "19:30" and e[0]["venue"] == "Forum" and e[0]["category"] == "Music", e
assert api.parse_ticketmaster({}) == []
print("all parser tests passed")
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
now = datetime.now(timezone.utc)
rss = "<rss><channel>" + "".join(
  f"<item><title>Story {d}</title><link>l{d}</link><pubDate>{format_datetime(now - timedelta(days=d))}</pubDate></item>"
  for d in (0, 3, 6, 8, 20)) + "<item><title>No date</title></item></channel></rss>"
r = api.parse_news_rss(rss, max_age_days=7)
assert [x["title"] for x in r] == ["Story 0", "Story 3", "Story 6"], r
assert len(api.parse_news_rss(rss)) == 6
print("age filter ok")
