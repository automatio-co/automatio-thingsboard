## Who it's for

Maintenance and operations teams asking "what does this alarm usually mean on this model, and what do I check first?", when the devices come from different makers and nobody has every manual at hand.

## What it does

Extends the default ThingsBoard root chain with **the alarm lookup flow** on the **Alarm Created** path:

- **Fetch Make and Model** reads the attributes `manufacturer` and `model` of the device.
- **Worth a Lookup?** lets the alarm through when the model is known and the device was not looked up in the last 24 hours.
- **Write the Question** puts the make, the model, the name of the alarm and its severity in a question. The name of the device, the measured values and the alarm details are not sent.
- **Save Asking** and **Let the Queue Go On** note the time and release the message, so that the queue does not wait for the lookup.
- **Write the Request** and **Ask Automatio** send the question to [automatio.ai](https://automatio.ai). A large language model there searches the web and writes the answer.
- **Read the Answer**, **Note the Problem** and **Save the Answer** save the result as server attributes: `automatioAnswer`, `automatioAlarm`, `automatioStatus` and `automatioAnsweredAt`.

Example of an answer, for the make Grundfos, the model CR 10-6 and the alarm "Motor temperature too high" (shortened; 63 seconds, 65 credits):

> Nothing is written about the CR 10-6 by name; this alarm is covered in the maker's manual for the whole CR/CRI/CRN range.
>
> 1. Ambient and cooling: measure the room temperature, clean dust from the fan cover and cooling fins, keep the required air clearances, remove any insulation round the motor.
> 2. Flow: confirm suction and discharge valves are fully open and the pump is not running against a closed valve or near-zero flow.
> 3. Starts: look for short cycling, since rapid restarts overheat the motor.

The answer lists at most five things to check, with the pages it used. It can be wrong: open the pages before you touch a machine.

## Requirements

- An API key from automatio.ai with agent runs switched on (**Integrations**, **API keys**). It is free to start: 1,000 credits, no card. Paid plans start at $18 a month. Each lookup uses credits.
- The attributes `manufacturer` and `model` on your devices (server, shared or client attributes)
- Alarm rules in ThingsBoard that create alarms for these devices
- Access from the ThingsBoard server to `https://automatio.ai`

## How to set up

1. ThingsBoard 4.4 and later: add a secret of the type text with the name `automatio-api-key` and your key as its value.
2. Click **Install** to open the install dialog. The dialog offers two paths:
   - **Bind to a profile**: enable **Set as profile default rule chain** and pick the device profile. The chain becomes that profile's default rule chain.
   - **Install only**: leave the toggle off. Then set the chain as the root, or move the alarm lookup flow into a nested rule chain and connect it to the **Alarm Created** output of **Message Type Switch**.
3. ThingsBoard 4.3 has no secrets: open **Ask Automatio** and replace `${secret:automatio-api-key;type:TEXT}` in the `Authorization` header by your key. An export of the chain then holds the key.
4. To see it work, set `manufacturer` and `model` on a test device and send telemetry that raises an alarm. The server attribute `automatioStatus` changes to `asking` at once and to `answered` after about a minute.

## How to customize

- **To look up the same device more often**: change `hours` in **Worth a Lookup?**.
- **To look up severe alarms only**: in **Worth a Lookup?**, return false unless `msg.severity` is `CRITICAL`.
- **To ask something else, or in another language**: change the text in **Write the Question**.
- **To run more lookups side by side**: raise **Max number of parallel requests** in **Ask Automatio**. The default is one at a time.
- **To show the answer to operators**: put `automatioAnswer` on the dashboard of the device with a widget that displays an attribute as text.

Source and tests: [github.com/automatio-co/automatio-thingsboard](https://github.com/automatio-co/automatio-thingsboard) (MIT).
