# Data sources

## Informal housing (exclusion `informal_housing`)

**In use (user choice, 2026-12-06):** INSEE recensement 2022, base infracommunale IRIS logement, `P22_RP_HABFOR / P22_RP` ("Habitations de fortune (DOM)"). An IRIS above `INFORMAL_IRIS_SHARE` (10 %) is excluded. Source URL: https://www.insee.fr/fr/statistiques/fichier/8647012/base-ic-logement-2022_csv.zip

The AUDeG layer below was tried first and dropped: it greyed 74 % of Cayenne.


- Layer: "Recensement du bâti spontané présent en 2015 (2018)", AUDeG (Agence d'urbanisme et de développement de la Guyane), via GéoGuyane.
- Content: one point per building (> 20 m²) seen on 2015 ortho-imagery without a building permit. 37 295 points. Communes: Cayenne, Kourou, Macouria, Mana, Matoury, Montsinéry-Tonnégrande, Rémire-Montjoly, Roura, Saint-Laurent du Maroni.
- Metadata: https://catalogue.geoguyane.fr/geonetwork/srv/681684d1-b7ff-4b26-91a9-140b638f948f
- Download (WFS GetFeature, GeoJSON, EPSG:2972): `https://datacarto.geoguyane.fr/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=l_urbaspontanee2015_s_973&outputFormat=application/json`
- Licence: "Données ouvertes. Utilisation libre sous réserve de mentionner la source (a minima le nom du producteur) et la date de sa dernière mise à jour." Attribution: AUDeG, 2018.
- Retrieved: 2026-12-06.
- Use: a 200 m cell holding >= 10 spontaneous buildings is an informal-housing area (`INFORMAL_MIN_BUILDINGS` in `exclusions.py`). Cells within `INFORMAL_BUFFER_M` (200 m) of an area are flagged.
- Limits:
  - "Spontaneous" means built without a permit, not a slum. The density threshold keeps clusters and drops isolated houses.
  - Outside the 9 communes listed, no cell is flagged.
- Not used:
  - "Recensement du bâti spontané présent en 2019 (2023)" (uuid e916babc-a257-459f-ace8-213ceb8d6bf9): newer, but its WFS layer `l_urbaspontanee2019_s_973` answers "Unauthorized" and the Atom feed is empty.
  - "Secteurs d'urbanisation spontanée ayant fait l'objet de visites de terrain (2018)" (`l_urbaspontaneeterrain2018_s_973`): polygons of surveyed sectors, several km wide; too coarse.
  - Old per-dataset WFS URLs `datacarto.geoguyane.fr/WFS/<uuid>` return 404; the shared endpoint `datacarto.geoguyane.fr/wfs` works.

## Schools (Éducation nationale, data.education.gouv.fr)

- Licence: Licence Ouverte / Etalab 2.0. Read through the Opendatasoft export API, cached in `data/raw`.
- Directory (coordinates, UAI): `fr-en-annuaire-education`.
- Bac results: `fr-en-indicateurs-de-resultat-des-lycees-gt_v2`, `fr-en-indicateurs-de-resultat-des-lycees-denseignement-professionnels`.
- Student counts, latest rentrée:
  - lycées: `fr-en-lycee_gt-effectifs-niveau-sexe-lv` + `fr-en-lycee_pro-effectifs-niveau-sexe-mef` (summed per site);
  - collèges: `fr-en-college-effectifs-niveau-sexe-lv` (incl. SEGPA, ULIS);
  - écoles (maternelle, élémentaire, primaire): `fr-en-ecoles-effectifs-nb_classes` (pupils and classes).
- Matching: `schools.py` links a BPE point to a directory entry within 300 m, or within 4 km with a shared name word.

## Address search (web app, at runtime)

- IGN Géoplateforme geocoder `https://data.geopf.fr/geocodage/search` (Base Adresse Nationale, Licence Ouverte). Free, no key, CORS open.
- The browser sends the typed text, the department code and the territory centre. Nothing else.

## OSM extracts for routing

- Overseas: Geofabrik extracts (`guyane`, `guadeloupe`, `martinique`, `reunion`), ODbL.
- Mainland: `france-latest.osm.pbf` from the openstreetmap.fr mirror (https://download.openstreetmap.fr/extracts/europe/, 2026-11-23 data; Geofabrik served 2 MB/s, the mirror 14 MB/s), ODbL. Cut per department plus 40 km with osmium-tool (`pipeline/scripts/extract_departements.py`).
- Department list, regions and bounding boxes: geo.api.gouv.fr (`pipeline/scripts/departements.py` -> `pipeline/departements.json`).
- DVF does not cover Moselle, Bas-Rhin and Haut-Rhin (Alsace-Moselle land register): their prices stay unknown.
