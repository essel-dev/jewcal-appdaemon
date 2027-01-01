# jewcal-appdaemon

Offline, event-driven Home Assistant [AppDaemon](https://appdaemon.readthedocs.io/) app for the Jewish (Hebrew) calendar, Shabbos, Yom Tov, Issur Melacha, and Zmanim —
powered by [`jewcal`](https://github.com/essel-dev/jewcal).

## How It Works

No polling — sensors are scheduled to update only when needed:

- Schedules `binary_sensor.jewcal_is_issur_melacha` to turn `on` at candle lighting (or Plag Hamincha) on Erev Shabbos / Erev Yom Tov.
- Refreshes all sensors at Tzeis when the Jewish day rolls over, turning `binary_sensor.jewcal_is_issur_melacha` `off` on Motzaei Shabbos / Yom Tov.
- Updates immediately whenever `input_boolean.jewcal_issur_melacha_starts_plag` is toggled.

## Example Home Assistant Dashboards

<img src="docs/dashboard-entities.png" alt="JewCal Entities Dashboard" width="600">

<details>
<summary>Entities Dashboard YAML</summary>

```yaml
title: JewCal
path: jewcal
type: sections
max_columns: 2
icon: mdi:candle
sections:
  - type: grid
    cards:
      - type: entities
        state_color: true
        entities:
          - type: section
            label: JewCal
          - entity: sensor.jewcal_date
            name: Jewish Date
            secondary_info: last-changed
          - entity: sensor.jewcal_date
            type: attribute
            attribute: gregorian
            name: Gregorian Date
            secondary_info: last-changed
          - entity: sensor.jewcal_date
            type: attribute
            attribute: events
            name: Events
            secondary_info: last-changed
          - entity: sensor.jewcal_date
            type: attribute
            attribute: diaspora
            name: Diaspora
            secondary_info: last-changed
          - type: section
          - entity: binary_sensor.jewcal_is_erev
            name: Is Erev
            secondary_info: last-changed
          - entity: sensor.jewcal_shabbos
            name: Shabbos
            secondary_info: last-changed
          - entity: sensor.jewcal_yom_tov
            name: Yom Tov
            secondary_info: last-changed
          - entity: sensor.jewcal_action
            secondary_info: last-changed
          - type: section
          - entity: binary_sensor.jewcal_is_issur_melacha
            secondary_info: last-changed
  - type: grid
    cards:
      - type: entities
        state_color: true
        entities:
          - type: section
            label: Zmanim
          - entity: sensor.jewcal_siren
            secondary_info: last-changed
            format: datetime
          - entity: sensor.jewcal_plag_hamincha
            secondary_info: last-changed
            format: datetime
          - entity: sensor.jewcal_candle_lighting
            secondary_info: last-changed
            format: datetime
          - type: section
          - entity: sensor.jewcal_tzeis
            secondary_info: last-changed
            format: datetime
          - entity: sensor.jewcal_tzeis
            type: attribute
            attribute: method
            name: Method
            secondary_info: last-changed
          - type: section
            label: Helper
          - entity: input_boolean.jewcal_issur_melacha_starts_plag
            secondary_info: last-changed
      - type: entities
        state_color: true
        entities:
          - entity: sensor.jewcal_version
            secondary_info: last-changed
          - entity: sensor.jewcal_version
            secondary_info: last-changed
            type: attribute
            attribute: app_version
            name: App Version
```

</details>

<img src="docs/dashboard-tiles.png" alt="JewCal Tiles Dashboard" width="400">

<details>
<summary>Tiles Card YAML</summary>

```yaml
type: vertical-stack
cards:
  - type: tile
    entity: sensor.jewcal_date
    state_content:
      - state
      - gregorian
      - events
  - type: grid
    square: false
    columns: 2
    cards:
      - type: tile
        entity: binary_sensor.jewcal_is_erev
      - type: tile
        entity: binary_sensor.jewcal_is_issur_melacha
  - type: grid
    square: false
    columns: 3
    cards:
      - type: tile
        entity: sensor.jewcal_shabbos
        vertical: true
      - type: tile
        entity: sensor.jewcal_yom_tov
        vertical: true
      - type: tile
        entity: sensor.jewcal_action
        vertical: true
  - type: grid
    square: false
    columns: 4
    cards:
      - type: button
        entity: input_boolean.jewcal_issur_melacha_starts_plag
        name: Start Plag
        show_state: true
      - type: button
        entity: sensor.jewcal_siren
        show_state: true
      - type: conditional
        conditions:
          - entity: input_boolean.jewcal_issur_melacha_starts_plag
            state: 'on'
        card:
          type: button
          entity: sensor.jewcal_plag_hamincha
          name: Plag
          show_state: true
      - type: conditional
        conditions:
          - entity: input_boolean.jewcal_issur_melacha_starts_plag
            state: 'off'
        card:
          type: button
          entity: sensor.jewcal_candle_lighting
          name: Candles
          show_state: true
      - type: button
        entity: sensor.jewcal_tzeis
        show_state: true
```

</details>

## Installation

Requires the [AppDaemon add-on](https://appdaemon.readthedocs.io/en/latest/ADDON.html) (or standalone AppDaemon).

1. Add `jewcal` to your AppDaemon add-on configuration under `python_packages`:

```yaml
python_packages:
  - jewcal
```

2. Copy [`jewcal_appdaemon.py`](jewcal_appdaemon.py) into your AppDaemon `apps/` folder.

<details>
<summary>Optional: Download / auto-update on AppDaemon startup via <code>init_commands</code></summary>

```yaml
init_commands:
  - >-
    curl -fsSL https://raw.githubusercontent.com/essel-dev/jewcal-appdaemon/main/jewcal_appdaemon.py
    -o /config/appdaemon/apps/jewcal_appdaemon.py.tmp
    && mv /config/appdaemon/apps/jewcal_appdaemon.py.tmp /config/appdaemon/apps/jewcal_appdaemon.py
    || true
```

*(Downloads atomically, overwrites local edits, and keeps the existing copy if offline.)*

</details>

## Configuration

Add the following to your AppDaemon `apps.yaml`:

```yaml
jewcal:
  module: jewcal_appdaemon
  class: JewcalAppDaemon
  latitude: !secret LATITUDE
  longitude: !secret LONGITUDE
  # Optional (defaults shown):
  diaspora: true
  hadlokas_haneiros_minutes: 18
  tzeis_minutes: 72
  use_tzeis_hakochavim: true
  siren_minutes: 40
```

### Optional Helper

Create an `input_boolean.jewcal_issur_melacha_starts_plag` helper in Home Assistant if you want a toggle to start Issur Melacha at Plag Hamincha instead of candle lighting.

## Entities Created

### Calendar & Events

| Entity | Description |
| --- | --- |
| `sensor.jewcal_date` | Current Jewish date (includes `gregorian`, `events`, and `jewcal.to_dict()` attributes) |
| `sensor.jewcal_shabbos` | `(Erev) Shabbos` or `off` |
| `sensor.jewcal_yom_tov` | `(Erev) Yom Tov` or `off` |
| `sensor.jewcal_action` | `Candles`, `Havdalah`, or `off` |
| `sensor.jewcal_version` | Installed `jewcal` version |

### Binary Sensors

| Entity | Description |
| --- | --- |
| `binary_sensor.jewcal_is_erev` | `on` on Erev Shabbos / Erev Yom Tov |
| `binary_sensor.jewcal_is_issur_melacha` | `on` during Issur Melacha (turns `on` at candle lighting / Plag Hamincha, `off` at Tzeis on Motzaei Shabbos / Yom Tov) |

### Zmanim

| Entity | Description |
| --- | --- |
| `sensor.jewcal_plag_hamincha` | Plag Hamincha timestamp |
| `sensor.jewcal_candle_lighting` | Candle lighting timestamp |
| `sensor.jewcal_siren` | Pre-Shabbos / Yom Tov siren (`siren_minutes` before candle lighting / Plag Hamincha) |
| `sensor.jewcal_tzeis` | Tzeis timestamp (includes `method` attribute) |

*Zmanim are astronomical calculations; consult your local authority for halachic observance.*
