"""Add an on/off checkbox for an optional feature to a library part (.mmg).

    python Tools\add_toggle.py <part.mmg> <key> <label> <feature_node> <before_widget>

The feature's mask node gets a Switch after it (input 0 = constant 0, input 1 = the feature) and everything that read the
feature now reads the switch. The checkbox is a config control with the configurations False / True (the app draws a
checkbox) placed before the widget <before_widget>. Off skips computing the feature; its settings keep their values.
Running it twice for the same key does nothing. Afterwards sync the materials that use the part.
"""
import json
import sys


def add_toggle(path, key, label, feature, before):
    d = json.load(open(path))
    nodes = {n["name"]: n for n in d["nodes"]}
    remote = nodes["gen_parameters"]
    if any(w["name"] == key for w in remote["widgets"]):
        return "already there: %s in %s" % (key, path)
    if feature not in nodes:
        raise KeyError("no node %s in %s" % (feature, path))
    sw = key + "_sw"
    off = key + "_off"
    pos = nodes[feature].get("node_position", {"x": 0, "y": 0})
    for c in d["connections"]:
        if c["from"] == feature and c["from_port"] == 0:
            c["from"] = sw
    d["nodes"].append({"name": off, "type": "math", "node_position": {"x": pos["x"], "y": pos["y"] + 120},
                       "parameters": {"op": 0, "default_in1": 0, "default_in2": 0, "clamp": False}})
    d["nodes"].append({"name": sw, "type": "switch", "node_position": {"x": pos["x"] + 200, "y": pos["y"] + 60},
                       "parameters": {"choices": 2, "outputs": 1, "source": 1}})
    d["connections"] += [{"from": off, "from_port": 0, "to": sw, "to_port": 0}, {"from": feature, "from_port": 0, "to": sw, "to_port": 1}]
    widget = {"name": key, "label": label, "shortdesc": label, "type": "config_control",
              "longdesc": "Turns this feature on or off as a whole; its settings keep their values. Off also skips computing it.",
              "linked_widgets": [{"node": sw, "widget": "source"}],
              "configurations": {"False": [{"node": sw, "widget": "source", "value": 0}], "True": [{"node": sw, "widget": "source", "value": 1}]}}
    names = [w["name"] for w in remote["widgets"]]
    remote["widgets"].insert(names.index(before) if before in names else len(names), widget)
    remote["parameters"][key] = True
    d["parameters"][key] = True
    json.dump(d, open(path, "w"), indent="\t", sort_keys=True)
    return "added %s to %s" % (key, path)


if __name__ == "__main__":
    if len(sys.argv) != 6:
        print(__doc__)
        sys.exit(1)
    print(add_toggle(*sys.argv[1:]))
