# Rhythm Energy for Home Assistant

Imports hourly electricity usage and cost from [Rhythm Energy](https://www.gotrhythm.com) (Texas) into Home Assistant's Energy dashboard.

Unofficial. Not affiliated with or endorsed by Rhythm. It uses the private API behind Rhythm's customer portal, which can change without notice.

## Install

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/paulhmorris/ha-rhythm-energy` as an **Integration**.
2. Download **Rhythm Energy** and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Rhythm Energy**, then enter your Rhythm email and password. If you normally sign in with a one-time link, set a password on your Rhythm account first.

Home Assistant stores the password in its config storage, because Rhythm sessions expire within minutes.

## Energy dashboard

Under **Settings → Dashboards → Energy → Grid consumption**, add `Rhythm <address> consumption`, choose **Use an entity tracking the total costs**, and select `Rhythm <address> cost`.

With solar, `return` and `compensation` are available for **Return to grid**.

## What you get

**Hourly statistics**, up to a year back on first install:

| Statistic | Unit |
| --- | --- |
| Consumption | kWh |
| Cost | USD |
| Return (solar) | kWh |
| Compensation (solar) | USD |

**Sensors** for each address: bill period consumption, bill period cost, and the time the data runs through.

## Limits

- Rhythm publishes usage two to three days late. The integration checks every six hours, and recent days stay empty until then.
- Hourly values are statistics, not sensor states, so they show up in the Energy dashboard and statistics cards but can't trigger automations.
- Cost is usage times the hourly rate Rhythm reports. It may differ from your bill.
- When DST ends, Rhythm reports both 1 AM hours as one total. The integration splits it evenly.
- Solar import follows the API's fields but hasn't been tested on a solar account.

## Development

```sh
uv venv --python 3.14 .venv
uv pip install -p .venv -r requirements-test.txt
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```
