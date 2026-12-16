# Notice — data source and attribution

Character data in `data/matrix.json` and `data/taxa.json`, and every source snippet stored
with a coded value, are derived from **amanitaceae.org** — *Studies in the Amanitaceae*,
by **R. E. Tulloss, Zhu L. Yang, et al.** That content is published under a Creative Commons
licence; reuse for this project was cleared with attribution. Each taxon in the app links back
to its source description, and each coded value keeps its source snippet, coding method and
confidence. Keep this attribution in any fork or deployment.

`data/sections.json` is different: it is an **editorial prior** written for this project
(after Bas 1969; Tulloss; Cui et al. 2018), not source data, and it only ranks sections —
it never removes a taxon.

Taxon names are cross-checked against Index Fungorum, MycoBank and GBIF. Descriptions and the
species list are crawled from the dikarya.us static mirror of amanitaceae.org
(https://dikarya.us/amanitaceae/), politely (robots.txt, 5 s delay, every page fetched once).
MushroomObserver's `/api2/` is disallowed by robots.txt and is not used.

**Not an edibility guide.** Several Amanitaceae are deadly. Nothing in this repository may be
used to decide whether a mushroom is safe to eat.
