"""Writes rule-chain/automatio-alarm-lookup.json: ThingsBoard's default root chain plus the alarm lookup flow."""
import json
import pathlib

HERE = pathlib.Path(__file__).parent
RULE = "org.thingsboard.rule.engine."
DEBUG = {"failuresEnabled": True, "allEnabled": False, "allEnabledUntil": 0}


def script(name):
    return (HERE / "scripts" / f"{name}.tbel").read_text().strip()


def transform(name):
    return {"scriptLang": "TBEL", "jsScript": "return {msg: msg, metadata: metadata, msgType: msgType};", "tbelScript": script(name)}


SAVE = {
    "processingSettings": {"type": "ON_EVERY_MESSAGE"},
    "scope": "SERVER_SCOPE",
    "notifyDevice": False,
    "sendAttributesUpdatedNotification": False,
    "updateAttributesOnlyOnValueChange": False,
}

ADDED = [
    ("Fetch Make and Model", "metadata.TbGetAttributesNode", 1, (1130, 620), {
        "clientAttributeNames": ["manufacturer", "model"],
        "sharedAttributeNames": ["manufacturer", "model"],
        "serverAttributeNames": ["manufacturer", "model", "automatioAskedAt"],
        "latestTsKeyNames": [],
        "tellFailureIfAbsent": False,
        "getLatestValueWithTs": False,
        "fetchTo": "METADATA",
    }, "Reads the make and the model from the attributes of the device."),
    ("Worth a Lookup?", "filter.TbJsFilterNode", 0, (1400, 620),
     {"scriptLang": "TBEL", "jsScript": "return true;", "tbelScript": script("worth-a-lookup")},
     "Only with a known model, and at most once in 24 hours for a device."),
    ("Write the Question", "transform.TbTransformMsgNode", 0, (1670, 620), transform("question"),
     "The make, the model, the name of the alarm and its severity. Nothing else is sent."),
    ("Save Asking", "telemetry.TbMsgAttributesNode", 3, (1940, 620), SAVE, "Notes the time of the lookup."),
    ("Let the Queue Go On", "flow.TbAckNode", 0, (1940, 740), {"version": 0},
     "A lookup takes a minute or more. Without this node the queue would wait for it."),
    ("Write the Request", "transform.TbTransformMsgNode", 0, (1670, 740), transform("request"), ""),
    ("Ask Automatio", "rest.TbRestApiCallNode", 3, (1400, 740), {
        "restEndpointUrlPattern": "https://automatio.ai/api/v1/agent",
        "requestMethod": "POST",
        "headers": {
            "Content-Type": "application/json",
            "Authorization": "Bearer ${secret:automatio-api-key;type:TEXT}",
        },
        "useSimpleClientHttpFactory": False,
        "readTimeoutMs": 280000,
        "maxParallelRequestsCount": 1,
        "parseToPlainText": False,
        "enableProxy": False,
        "useSystemProxyProperties": False,
        "proxyScheme": None,
        "proxyHost": None,
        "proxyPort": 0,
        "proxyUser": None,
        "proxyPassword": None,
        "credentials": {"type": "anonymous"},
        "ignoreRequestBody": False,
        "maxInMemoryBufferSizeInKb": 256,
    }, "One lookup at a time. The API key is the secret automatio-api-key."),
    ("Read the Answer", "transform.TbTransformMsgNode", 0, (1130, 740), transform("answer"), ""),
    ("Note the Problem", "transform.TbTransformMsgNode", 0, (1400, 860), transform("problem"), ""),
    ("Save the Answer", "telemetry.TbMsgAttributesNode", 3, (1130, 860), SAVE,
     "Server attributes automatioAnswer, automatioAlarm, automatioStatus and automatioAnsweredAt."),
]

LINES = [
    ("Message Type Switch", "Fetch Make and Model", "Alarm Created"),
    ("Fetch Make and Model", "Worth a Lookup?", "Success"),
    ("Worth a Lookup?", "Write the Question", "True"),
    ("Write the Question", "Save Asking", "Success"),
    ("Save Asking", "Let the Queue Go On", "Success"),
    ("Let the Queue Go On", "Write the Request", "Success"),
    ("Write the Request", "Ask Automatio", "Success"),
    ("Ask Automatio", "Read the Answer", "Success"),
    ("Ask Automatio", "Note the Problem", "Failure"),
    ("Read the Answer", "Save the Answer", "Success"),
    ("Read the Answer", "Note the Problem", "Failure"),
    ("Note the Problem", "Save the Answer", "Success"),
]

root = json.loads((HERE / "ci" / "default-root-chain.json").read_text())
nodes = root["metadata"]["nodes"]
for name, kind, version, (x, y), configuration, note in ADDED:
    nodes.append({
        "type": RULE + kind,
        "name": name,
        "debugSettings": DEBUG,
        "singletonMode": False,
        "queueName": None,
        "configurationVersion": version,
        "configuration": configuration,
        "additionalInfo": {"description": note, "layoutX": x, "layoutY": y},
    })
index = {node["name"]: at for at, node in enumerate(nodes)}

chain = {
    "ruleChain": {
        "additionalInfo": {"description": "Looks up every new alarm on the web for the make and model of the device and saves what to check as an attribute."},
        "name": "Look Up New Alarms with Automatio",
        "type": "CORE",
        "firstRuleNodeId": None,
        "root": False,
        "debugMode": False,
        "configuration": None,
    },
    "metadata": {
        "firstNodeIndex": root["metadata"]["firstNodeIndex"],
        "nodes": nodes,
        "connections": root["metadata"]["connections"]
        + [{"fromIndex": index[a], "toIndex": index[b], "type": kind} for a, b, kind in LINES],
        "ruleChainConnections": [],
    },
}
out = HERE / "rule-chain" / "automatio-alarm-lookup.json"
out.write_text(json.dumps(chain, indent=2, ensure_ascii=False) + "\n")
print(out, len(nodes), "nodes")
