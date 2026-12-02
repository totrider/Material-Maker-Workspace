"""Group a library part's controls into sections (header rows) and put each feature switch first in its section.

Used as a module:  set_sections(path, [("General", ["amount", ...]), ("Dents", ["dents_on", "dent_depth", ...]), ...])
Every widget of the part must be listed exactly once. A config switch (False/True) that is first in its section is
relabelled "Enabled"; in the custom Material Maker build it then folds the rest of its section when off.
Section headers need the custom build. Afterwards sync the materials that use the part.
"""
import json
import re


def set_sections(path, layout):
    d = json.load(open(path))
    remote = [n for n in d["nodes"] if n["type"] == "remote"][0]
    widgets = {w["name"]: w for w in remote["widgets"] if w.get("type") != "section"}
    listed = [n for _, names in layout for n in names]
    missing = sorted(set(widgets) - set(listed))
    unknown = sorted(set(listed) - set(widgets))
    if missing or unknown or len(listed) != len(set(listed)):
        raise ValueError("%s: not listed %s, unknown %s" % (path, missing, unknown))
    for k in [k for k in remote["parameters"] if k.startswith("sec_")]:
        remote["parameters"].pop(k)
        d["parameters"].pop(k, None)
    out = []
    for label, names in layout:
        key = "sec_" + re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
        out.append({"name": key, "label": label, "shortdesc": label, "type": "section"})
        remote["parameters"][key] = 0
        d["parameters"][key] = 0
        for i, n in enumerate(names):
            w = widgets[n]
            if i == 0 and w.get("type") == "config_control" and sorted(w.get("configurations", {})) == ["False", "True"]:
                w["label"] = "Enabled"
                w["shortdesc"] = label + " enabled"
            out.append(w)
    remote["widgets"] = out
    json.dump(d, open(path, "w"), indent="\t", sort_keys=True)
    return "%s: %d sections" % (path, len(layout))
