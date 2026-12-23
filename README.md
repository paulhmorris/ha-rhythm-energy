# Rhythm Energy for Home Assistant

[Rhythm](https://www.gotrhythm.com) is a Texas electricity provider. This integration logs in to your account and copies your hourly usage and cost into Home Assistant's Energy dashboard. The first import goes back up to a year.

I'm a Rhythm customer and have no other connection to the company. The integration uses the private API behind their customer portal, so a change on their end could break it.

## Install

1. In HACS, open the three-dot menu, choose **Custom repositories**, and add `https://github.com/paulhmorris/ha-rhythm-energy` as an **Integration**.
2. Download **Rhythm Energy** and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration**, pick **Rhythm Energy**, and enter your Rhythm email and password.

If you sign in to Rhythm with one-time links, set a password on your account first. Home Assistant stores that password because Rhythm's sessions expire within minutes and the integration has to log in again for each update.

## Set up the Energy dashboard

In the Energy dashboard settings, add `Rhythm Energy consumption` under **Grid consumption**. For cost, choose **Use an entity tracking the total costs** and select `Rhythm Energy cost`. If your account covers more than one home, each name includes Rhythm's ID for that home.

If you have solar, add `Rhythm Energy return` under **Return to grid**, with `Rhythm Energy compensation` for the money you earned. My account doesn't have solar, so I haven't tested this part against real data. Please open an issue if the numbers look wrong.

## Late data

Rhythm publishes usage two to three days late. The integration checks every six hours, and the last few days stay blank until Rhythm posts them. A "Data through" sensor shows how far the data goes.

Because of the delay, hourly usage is stored as long-term statistics. You can chart it in the Energy dashboard or a statistics card, but you can't trigger automations from it. You also get sensors for usage and cost in the current bill period.

## Accuracy

Cost is your usage multiplied by the hourly rate Rhythm reports, and it may not match your bill.

When daylight saving time ends, Rhythm combines both 1 AM hours into one number. The integration gives half to each.

## Development

```sh
uv venv --python 3.14 .venv
uv pip install -p .venv -r requirements-test.txt
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```
