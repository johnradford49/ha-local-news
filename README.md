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
The integration includes a table card, and it loads automatically, so there's nothing to add under Resources. Edit a dashboard, choose **Add card**, search for **Local News & Alerts**, or paste:

```yaml
type: custom:local-news-card
```

It finds your Local News sensors by itself and shows each one as a table with colour-coded severity badges:

| Section | Columns |
|---|---|
| Weather warnings | Level · Warning · Issued |
| Flood warnings | Severity · Area · River/sea · Raised |
| Travel disruption | Type · Where · Impact (severity + delay) · Distance |
| Events | Date · Event · Venue · Distance |
| News | Headline · Source · Age |

Click a section heading to open the sensor's details. On narrow screens the less important columns are hidden.

Options (all optional):

```yaml
type: custom:local-news-card
title: Around home              # defaults to the device name; use "" for no header
sections: [weather_warnings, travel, news]   # which sections to show, and in what order
max_rows: 5                     # rows per table
hide_empty: true                # hide sections with nothing in them
device_id: 0123abcd...          # only needed if you've added more than one postcode
```

If you've changed the card's files, refresh your browser (or clear the app cache) after updating.

## Limitations and ideas
- News comes from a keyword search on your town, not the radius. If your town name is ambiguous (e.g. "Newport"), use a custom search.
- Flood warnings cover England only. Wales (NRW) and Scotland (SEPA) use different systems.
- National Rail disruption isn't included yet. It needs a free Darwin/Rail Data Marketplace token.
- Met Office warnings are for the whole region, not filtered to your radius.
