"""Installs the rule chain in a running ThingsBoard, raises alarms through the device API and reads what was sent and saved."""
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).parent
BASE = "http://localhost:8080"
SECRET = "${secret:automatio-api-key;type:TEXT}"
version = sys.argv[1]
token = None
failed = 0


def call(method, path, body=None, auth=True):
    request = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    if auth and token:
        request.add_header("X-Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            text = answer.read().decode()
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path}: {error.code} {error.read().decode()[:600]}")
    return json.loads(text) if text[:1] in ("{", "[") else text


def check(name, good, seen=""):
    global failed
    failed += not good
    print(("ok    " if good else "FAIL  ") + name + ("" if good else f"   saw: {seen}"), flush=True)


def until(test, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        value = test()
        if value:
            return value
        time.sleep(0.5)
    return test()


def sent(model=None):
    path = HERE / "sent.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    return [row for row in rows if model is None or model in row["body"]]


def attributes(device, scope="SERVER_SCOPE"):
    return {row["key"]: row["value"] for row in call("GET", f"/api/plugins/telemetry/DEVICE/{device['id']['id']}/values/attributes/{scope}")}


def login(name, password):
    return call("POST", "/api/auth/login", {"username": name, "password": password}, auth=False)["token"]


sysadmin = ("sysadmin@thingsboard.org", "sysadmin")
if version >= "4.4":
    # Since 4.4 the first administrator is made in the setup page.
    sysadmin = ("admin@example.com", "admin-Password-1")
    print(call("GET", "/api/noauth/setup/state", auth=False))
    call("POST", "/api/noauth/setup/complete", {"email": sysadmin[0], "password": sysadmin[1], "loadDemo": False}, auth=False)
token = login(*sysadmin)
tenant = call("POST", "/api/tenant", {"title": "Plant", "region": "Global"})
user = call("POST", "/api/user?sendActivationMail=false", {"tenantId": tenant["id"], "authority": "TENANT_ADMIN", "email": "plant@example.com"})
link = call("GET", f"/api/user/{user['id']['id']}/activationLink")
call("POST", "/api/noauth/activate?sendActivationMail=false", {"activateToken": link.split("activateToken=")[1], "password": "plant-password-1"}, auth=False)
token = login("plant@example.com", "plant-password-1")

file = json.loads((HERE.parent / "rule-chain" / "automatio-alarm-lookup.json").read_text())
ask = next(node for node in file["metadata"]["nodes"] if node["name"] == "Ask Automatio")
check("the file points to automatio.ai", ask["configuration"]["restEndpointUrlPattern"] == "https://automatio.ai/api/v1/agent")
check("the file holds no key", ask["configuration"]["headers"]["Authorization"] == "Bearer " + SECRET)
ask["configuration"]["restEndpointUrlPattern"] = "http://stand-in:9000/api/v1/agent"


def install(name):
    chain = call("POST", "/api/ruleChain", {**file["ruleChain"], "name": name})
    saved = call("POST", "/api/ruleChain/metadata", {**file["metadata"], "ruleChainId": chain["id"]})
    return chain, saved


with_secrets = version >= "4.4"
if with_secrets:
    call("POST", "/api/secret", {"name": "automatio-api-key", "type": "TEXT", "value": "test-key"})
else:
    chain_without_key, _ = install("Key not filled in")
    ask["configuration"]["headers"]["Authorization"] = "Bearer test-key"
chain, saved = install(file["ruleChain"]["name"])
check("all nodes and lines are there", len(saved["nodes"]) == 16 and len(saved["connections"]) == 17, (len(saved["nodes"]), len(saved["connections"])))


def profile(name, chain):
    made = call("POST", "/api/deviceProfile", {
        "name": name, "type": "DEFAULT", "transportType": "DEFAULT", "provisionType": "DISABLED", "defaultRuleChainId": chain["id"],
        "profileData": {"configuration": {"type": "DEFAULT"}, "transportConfiguration": {"type": "DEFAULT"}, "provisionConfiguration": {"type": "DISABLED"}, "alarms": None},
    })
    rule = lambda text: {"condition": {"type": "SIMPLE", "expression": {"type": "TBEL", "expression": text}}, "alarmDetails": "Hall 7, ask Mrs Private"}
    call("POST", "/api/calculatedField", {
        "entityId": made["id"], "type": "ALARM", "name": "Coolant temperature too high",
        "configuration": {
            "type": "ALARM",
            "arguments": {"temperature": {"refEntityKey": {"key": "temperature", "type": "TS_LATEST"}}},
            "createRules": {"MAJOR": rule("return temperature > 90;")},
            "clearRule": rule("return temperature < 50;"),
        },
    })
    return made


pumps = profile("Pumps", chain)


def device(name, kind=pumps, **server):
    made = call("POST", "/api/device", {"name": name, "label": "Private label", "deviceProfileId": kind["id"]})
    made["token"] = call("GET", f"/api/device/{made['id']['id']}/credentials")["credentialsId"]
    if server:
        call("POST", f"/api/plugins/telemetry/DEVICE/{made['id']['id']}/attributes/SERVER_SCOPE", server)
    return made


def report(made, value):
    call("POST", f"/api/v1/{made['token']}/telemetry", {"temperature": value}, auth=False)


def alarms(made, status="ANY"):
    return call("GET", f"/api/alarm/DEVICE/{made['id']['id']}?searchStatus={status}&pageSize=20&page=0")["data"]


time.sleep(5)

slow = device("Secret pump of hall 7", manufacturer="Grundfos", model="SLOW-1")
call("POST", f"/api/v1/{slow['token']}/attributes", {"firmware": "v1.2"}, auth=False)
report(slow, 95.5)
check("the alarm is raised", until(lambda: alarms(slow)))
asking = until(lambda: attributes(slow).get("automatioStatus") == "asking" and attributes(slow))
check("the status says asking while it waits", asking and asking["automatioAlarm"] == "Coolant temperature too high", attributes(slow))
other = device("Second pump", manufacturer="Wilo", model="QUICK \"2\"")
report(other, 20)
latest = until(lambda: call("GET", f"/api/plugins/telemetry/DEVICE/{other['id']['id']}/values/timeseries?keys=temperature")["temperature"][0]["value"] == "20", 15)
check("other devices are saved while it waits", latest)
done = until(lambda: attributes(slow).get("automatioStatus") == "answered" and attributes(slow), 60)
check("the answer comes after 25 seconds", done, attributes(slow))
import re
answer = eval(re.search(r"ANSWER = (.*)", (HERE / "stand_in.py").read_text()).group(1))
check("the answer is saved as it came", done and done["automatioAnswer"] == answer, done)
check("the client attribute is saved as before", attributes(slow, "CLIENT_SCOPE").get("firmware") == "v1.2", attributes(slow, "CLIENT_SCOPE"))
rows = sent("SLOW-1")
check("one request went out", len(rows) == 1, len(rows))
body = json.loads(rows[0]["body"])
print(body["goal"])
check("with the key and as JSON", rows[0]["key"] == "Bearer test-key" and rows[0]["type"].startswith("application/json"), rows[0])
check("the request waits and names the alarm", body["wait"] is True and body["idempotencyKey"] == "thingsboard-" + alarms(slow)[0]["id"]["id"], body)
check("make, model, alarm and severity are in it", all(word in body["goal"] for word in ("Make: Grundfos\n", "Model: SLOW-1\n", "Alarm: Coolant temperature too high\n", "Severity: MAJOR\n")))
check("name, label, value and details are not", not any(word in rows[0]["body"] for word in ("hall 7", "Hall 7", "Private", "95.5", slow["id"]["id"])))

report(slow, 20)
check("the alarm is cleared", until(lambda: alarms(slow, "CLEARED")))
report(slow, 97)
check("and raised again", until(lambda: len(alarms(slow)) == 2), len(alarms(slow)))
unknown = device("No model", manufacturer="Grundfos")
report(unknown, 95)
check("a device without a model raises its alarm", until(lambda: alarms(unknown)))
time.sleep(6)
check("no second lookup within 24 hours", len(sent("SLOW-1")) == 1, len(sent("SLOW-1")))
check("no lookup without a model", len(sent()) == 1 and "automatioStatus" not in attributes(unknown), len(sent()))

report(other, 95)
check("quotes in the model do no harm", until(lambda: attributes(other).get("automatioStatus") == "answered"), attributes(other))
check("they are taken out", sent("QUICK") and "Model: QUICK 2\n" in json.loads(sent("QUICK")[0]["body"])["goal"], sent("QUICK"))
client = device("Reports its own model")
call("POST", f"/api/v1/{client['token']}/attributes", {"manufacturer": "KSB", "model": "CLIENT-1"}, auth=False)
until(lambda: attributes(client, "CLIENT_SCOPE").get("model"))
report(client, 95)
check("a model the device reports itself works", until(lambda: attributes(client).get("automatioStatus") == "answered"), attributes(client))

for model, text, again in (
    ("LATE-1", "no answer: it took longer than four minutes", False),
    ("BROKE-1", "no answer: the Automatio account has no credits left (402)", True),
    ("ODD-1", "no answer: automatio.ai sent no result", False),
):
    made = device("Device " + model, model=model)
    report(made, 95)
    seen = until(lambda: str(attributes(made).get("automatioStatus")).startswith("no answer") and attributes(made))
    check(f"{model}: {text}", seen and seen["automatioStatus"].startswith(text), attributes(made))
    print("      " + str(attributes(made).get("automatioStatus")))
    check(f"{model}: {'may ask again' if again else 'does not ask again'}", seen and (seen["automatioAskedAt"] == 0) == again, seen)

if not with_secrets:
    chain = chain_without_key
else:
    secret = call("GET", "/api/secret?name=automatio-api-key")
    call("PUT", f"/api/secret/{secret['id']['id']}/value", "wrong")
    chain, _ = install("Wrong key")
made = device("Wrong key", profile("Wrong key", chain), model="KEY-1")
time.sleep(4)
report(made, 95)
seen = until(lambda: str(attributes(made).get("automatioStatus")).startswith("no answer") and attributes(made))
check("a missing or wrong key is said", seen and seen["automatioStatus"] == "no answer: the API key was refused (401)", attributes(made))

print("FAILED: " + str(failed) if failed else "all passed")
sys.exit(bool(failed))
