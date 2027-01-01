# Look up new ThingsBoard alarms with Automatio

A rule chain for [ThingsBoard](https://thingsboard.io). When a device raises a new alarm, it searches the web for what that alarm usually points to on that make and model, and saves a short list of things to check as an attribute of the device.

A large language model at [automatio.ai](https://automatio.ai) writes the answer. It can be wrong, so open the linked pages before you touch a machine.

It extends the default root chain. Telemetry, attributes and RPC are handled as before; the lookup starts from the **Alarm Created** output of **Message Type Switch**.

## What leaves ThingsBoard

Four values: the make, the model, the name of the alarm and its severity. The name and label of the device, the measured values, the alarm details and the customer stay where they are.

The text around them is in [`scripts/question.tbel`](scripts/question.tbel).

## An answer

A real answer of 1 January 2027, for the make Grundfos, the model CR 10-6, the alarm "Motor temperature too high" and the severity MAJOR. It took 63 seconds and cost 65 credits.

```
Nothing is written about the CR 10-6 by name; this alarm is covered in the maker's manual for the whole CR/CRI/CRN range (which includes the CR 10), not in a model-specific page. On this pump family, "Motor temperature too high" is reported by the motor's thermal switch/thermistors and usually means heat, load or an electrical fault, not a failed sensor.

Things to check, safest and simplest first:
1. Ambient and cooling: measure the room temperature, clean dust from the fan cover and cooling fins, keep the required air clearances, remove any insulation round the motor.
2. Flow: confirm suction and discharge valves are fully open and the pump is not running against a closed valve or near-zero flow; a CR10 heats the pumped liquid 18 °F in about 3.5 minutes with no flow, and hot liquid means a hot motor and seal.
3. Starts: look for short cycling, since rapid restarts overheat the motor.
4. Electrical: lock out the supply, check terminal tightness; then measure supply voltage within ±10% of nameplate and current balance across the three phases.
5. Protection: verify the overload/motor protector is correctly rated; if all the above are fine, suspect motor bearings or windings and call a Grundfos service partner.

Pages used:
- https://www.grundfos.com/content/dam/local/en-in/page-assets/support/documents/1_CR.pdf
- https://www.grundfos.com/us/support/how-to-guides/how-to-find-troubleshooting-guides
- https://www.epumps.com/blogs/epumps/grundfos-cr-pump-troubleshooting-8-common-problems-and-how-to-fix-them
- https://boilerandchillernetwork.com/fault-codes/pmp-grundfos-hydrompc/67-too-high-motor-temperature-terminal-box.html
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
2. ThingsBoard 4.4 and later: add a secret of the type text with the name `automatio-api-key` and the key as its value.
3. Import [`rule-chain/automatio-alarm-lookup.json`](rule-chain/automatio-alarm-lookup.json) under **Rule chains**. On ThingsBoard 4.3, which has no secrets, open the node **Ask Automatio** and replace `${secret:automatio-api-key;type:TEXT}` in the `Authorization` header by the key. An export of the chain then holds the key.
4. Choose the chain as the default rule chain of a device profile, or make it the root chain.
5. Give your devices the attributes `manufacturer` and `model`. Server, shared and client attributes all work; a device without `model` is skipped.

## Limits

- A device is looked up at most once in 24 hours. Change `hours` in the node **Worth a Lookup?**.
- One lookup runs at a time, and each uses credits. When many devices raise an alarm at once, each of them is looked up, one after the other.
- A lookup takes about a minute, sometimes longer. After four minutes the chain stops waiting.
- When ThingsBoard restarts during a lookup, or a proxy answers in place of automatio.ai, the status stays `asking`. The next alarm after 24 hours asks again.

## Build and test

`python3 build.py` writes the JSON file from the scripts in `scripts/`. The [CI](.github/workflows/ci.yml) imports it into ThingsBoard 4.3.1.9 and 4.4.2.1, raises alarms through the device API and checks every request and every saved attribute. A small stand-in plays automatio.ai there; the answer above came from the real service, asked with the same request outside ThingsBoard.

## Licence

MIT. The nodes of the default root chain come from ThingsBoard 4.3 (Apache License 2.0, The ThingsBoard Authors).
