# Local News & Alerts for Home Assistant

A custom integration for UK homes. You enter a **postcode and a radius**, and it gives you sensors for:

| Sensor | Source | Key needed? | Notes |
|---|---|---|---|
| **News** | Google News RSS (searches for your town) | No | Last 7 days by default (adjustable 1–30 days), newest first |
| **Weather warnings** | Met Office severe weather warnings | No | Yellow, amber and red, for your Met Office region |
| **Flood warnings** | Environment Agency | No | Within your radius. **England only** |
| **Travel disruption** | TomTom Traffic + TfL | TomTom: free key · TfL: none | Road incidents within your radius. In London it also covers Tube, Overground, DLR, Elizabeth line and tram status |
| **Events** | Ticketmaster Discovery | Free key | Upcoming events within your radius |

Each sensor's **state is the number of items**. The items themselves (title, link, severity, distance and so on) are in the attributes, so they can go straight onto a dashboard card.

The postcode is looked up with [postcodes.io](https://postcodes.io), which is free. You can also enter just the first half of a postcode (e.g. `SW1A`) if you'd rather not store your exact one.

## Install

**HACS:** go to HACS → ⋮ → Custom repositories, add `https://github.com/johnradford49/ha-local-news` with type *Integration*, then install it and restart.

**Manual:** copy `custom_components/local_news` into your `/config/custom_components/` folder and restart Home Assistant.

Then go to **Settings → Devices & services → Add integration → Local News & Alerts**.

### Free API keys (optional)
- **TomTom** (road incidents): sign up at https://developer.tomtom.com. The free tier allows 2,500 calls a day; at the default 15-minute refresh this uses about 96.
- **Ticketmaster** (events): sign up at https://developer.ticketmaster.com and use the "Consumer Key".

You can add or change keys later under **Configure**. The Travel and Events sensors appear once a key is set. In London the Travel sensor appears even without a key, because it uses TfL.

### Options (Configure button)
- Radius (1 to 50 km)
- Met Office warning region. This is guessed from your postcode. **Check it if you're in Scotland**, which has five regions.
- How old news can be (default 7 days)
- Custom news search, e.g. `"Bath" OR "Keynsham"`
- Update interval (default 15 min)

## Automations
When a new weather warning, flood warning or major travel disruption appears, the integration fires an event called `local_news_new_alert`:

```yaml
alias: Notify on new local alert
triggers:
  - trigger: event
    event_type: local_news_new_alert
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "⚠️ {{ trigger.event.data.category | replace('_', ' ') | title }}"
      message: "{{ trigger.event.data.title }}"
```

Or alert on amber or red weather only:

```yaml
triggers:
  - trigger: template
    value_template: >
      {{ state_attr('sensor.local_news_sw1a_1aa_weather_warnings', 'highest_level') in ['amber', 'red'] }}
```

## Dashboard card
Replace `sw1a_1aa` with your postcode. Check the exact entity IDs on the device page.

```yaml
type: markdown
title: Local
content: >
  {% set p = 'sensor.local_news_sw1a_1aa_' %}
  {% set w = state_attr(p ~ 'weather_warnings', 'warnings') or [] %}
  {% set f = state_attr(p ~ 'flood_warnings', 'warnings') or [] %}
  {% set t = state_attr(p ~ 'travel_disruption', 'disruptions') or [] %}
  {% set e = state_attr(p ~ 'events', 'events') or [] %}
  {% set n = state_attr(p ~ 'news', 'articles') or [] %}

  {% if w or f %}
  ### ⚠️ Warnings
  {% for x in w %}- **{{ x.level | upper }}**: [{{ x.title }}]({{ x.link }})
  {% endfor %}{% for x in f %}- 🌊 {{ x.title }}
  {% endfor %}
  {% endif %}

  {% if t %}
  ### 🚗 Travel
  {% for x in t[:6] %}- {{ x.title }}{% if x.delay_minutes %} (+{{ x.delay_minutes }} min){% endif %}{% if x.distance_km %}, {{ x.distance_km }} km{% endif %}
  {% endfor %}
  {% endif %}

  ### 📰 News
  {% for x in n[:6] %}- [{{ x.title }}]({{ x.link }}) · *{{ x.source }}*
  {% endfor %}

  {% if e %}
  ### 🎟️ Events
  {% for x in e[:5] %}- {{ x.date }}: [{{ x.title }}]({{ x.link }}) @ {{ x.venue }}
  {% endfor %}
  {% endif %}
```

## Limitations and ideas
- News comes from a keyword search on your town, not the radius. If your town name is ambiguous (e.g. "Newport"), use a custom search.
- Flood warnings cover England only. Wales (NRW) and Scotland (SEPA) use different systems.
- National Rail disruption isn't included yet. It needs a free Darwin/Rail Data Marketplace token.
- Met Office warnings are for the whole region, not filtered to your radius.
