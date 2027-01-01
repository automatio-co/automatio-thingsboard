# Look up new ThingsBoard alarms with Automatio

A rule chain for [ThingsBoard](https://thingsboard.io). When a device raises a new alarm, it searches the web for what that alarm usually points to on that make and model, and saves a short list of things to check as an attribute of the device.

A large language model at [automatio.ai](https://automatio.ai) writes the answer. It can be wrong, so open the linked pages before you touch a machine.

It extends the default root chain. Telemetry, attributes and RPC are handled as before; the lookup starts from the **Alarm Created** output of **Message Type Switch**.

## What leaves ThingsBoard

Four values: the make, the model, the name of the alarm and its severity. The name and label of the device, the measured values, the alarm details and the customer stay where they are.

For a pump, the question starts like this:

```
Make: Grundfos
Model: CR 10-6
Alarm: Coolant temperature too high
Severity: MAJOR
```

## What is saved

Server attributes of the device:

| Attribute | Value |
| --- | --- |
| `automatioStatus` | `asking`, `answered`, or `no answer:` with the reason |
| `automatioAnswer` | what to check, with the pages it used |
| `automatioAlarm` | the alarm the answer is about |
| `automatioAnsweredAt`, `automatioAskedAt` | times in milliseconds |

Show `automatioAnswer` on a dashboard with any widget that displays an attribute as text.

## Set up

Needs ThingsBoard 4.3 or later, and alarm rules made there (the alarm rules under **Calculated fields** or in a device profile).

1. Make an API key at automatio.ai under **Integrations**, **API keys**, and switch on agent runs for it. It is free to start: 1,000 credits, no card. Paid plans start at $18 a month.
2. Import [`rule-chain/automatio-alarm-lookup.json`](rule-chain/automatio-alarm-lookup.json) under **Rule chains**.
3. Give it the key.
   - ThingsBoard 4.4 and later: add a secret of the type text with the name `automatio-api-key`, then open the chain and save it once.
   - ThingsBoard 4.3: open the node **Ask Automatio** and replace `${secret:automatio-api-key;type:TEXT}` in the `Authorization` header by the key. An export of the chain then holds the key.
4. Choose the chain as the default rule chain of a device profile, or make it the root chain.
5. Give your devices the attributes `manufacturer` and `model`. Server, shared and client attributes all work; a device without `model` is skipped.

## Limits

- A device is looked up at most once in 24 hours. Change `hours` in the node **Worth a Lookup?**.
- One lookup runs at a time, and each uses credits. When many devices raise an alarm at once, each of them is looked up, one after the other.
- A lookup usually takes one to three minutes. After four minutes the chain stops waiting.
- When ThingsBoard restarts during a lookup, or a proxy answers in place of automatio.ai, the status stays `asking`. The next alarm after 24 hours asks again.

## Build and test

`python3 build.py` writes the JSON file from the scripts in `scripts/`. The [CI](.github/workflows/ci.yml) imports it into ThingsBoard 4.3.1.9 and 4.4.2.1, raises alarms through the device API and checks every request and every saved attribute. A small stand-in plays automatio.ai there.

## Licence

MIT. The nodes of the default root chain come from ThingsBoard 4.3 (Apache License 2.0, The ThingsBoard Authors).
