import os as _os
HERE=_os.path.dirname(_os.path.abspath(__file__))
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(HERE)))

import json, gzip, glob
def load_all():
    obs = {}
    for fn in sorted(glob.glob(_os.path.join(HERE, "cache")+"/inat_pages/page_*.json.gz")):
        for o in json.loads(gzip.open(fn).read())["results"]:
            obs[o["id"]] = o
    return list(obs.values())
