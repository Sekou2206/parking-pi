# Parking Live

Compte en temps réel les places libres d'un parking filmé par une caméra branchée sur un Raspberry Pi.
Le Pi fait tout : il lit la caméra, lance l'algorithme et sert la webapp avec FastAPI.
Depuis le Mac, il suffit d'ouvrir l'adresse du Pi dans le navigateur.

```
Caméra  →  Raspberry Pi (FastAPI + algo)  →  WiFi  →  Navigateur du Mac
```

## Sur le Raspberry Pi

```bash
git clone https://github.com/Sekou2206/parking-pi.git && cd parking-pi && ./install.sh && ./run.sh
```

Le terminal affiche l'adresse à ouvrir, par exemple `http://192.168.1.42:8000`.

Pour que le serveur démarre tout seul quand le Pi s'allume :

```bash
./install.sh --service
```

## Sur le Mac (test sans le Pi)

```bash
./setup-mac.sh
PARKING_SOURCE=samples/parking.jpg PARKING_CONFIG=samples/config-photo.json ./run.sh
```

Puis ouvre http://localhost:8000 : les 5 places de la zone sont déjà dessinées (4 libres, 1 occupée).

## Utilisation

1. Onglet **Réglage** : clique sur Nouvelle place, puis sur les 4 coins de chaque place, puis Enregistrer.
2. Onglet **Direct** : l'image de la caméra avec les places en vert (libre) ou rouge (occupée).
3. Onglet **Vue algo** : ce que voit l'algorithme.
4. Astuce : englobe aussi un peu d'espace au dessus de chaque place, là où apparaît la carrosserie d'une voiture garée.
5. Si une place est mal détectée, regarde son taux dans Direct et ajuste le seuil dans Réglage.

## Comment marche l'algorithme

Chaque image passe en niveaux de gris puis en seuillage adaptatif : les contours et textures deviennent blancs.
Un sol vide reste presque noir, une voiture donne beaucoup de blanc.
Pour chaque place, on calcule le pourcentage de pixels blancs. Au dessus du seuil, la place est occupée.
Le lissage garde l'état majoritaire sur les dernières images pour éviter que ça clignote.

## Choisir la source vidéo

| Variable | Valeur | Effet |
| --- | --- | --- |
| `PARKING_SOURCE` | `auto` | caméra du Pi, sinon caméra USB (par défaut) |
| | `picamera` | caméra nappe du Pi |
| | `0`, `1` | caméra USB numéro 0, 1 |
| | `samples/parking.jpg` | photo ou vidéo de test |
| `PARKING_WIDTH` `PARKING_HEIGHT` | `640` `480` | résolution |
| `PARKING_CONFIG` | `data/config.json` | fichier des places et réglages |
| `PORT` | `8000` | port du serveur |

## API

| Route | Rôle |
| --- | --- |
| `GET /stream.mjpg` | flux vidéo annoté |
| `GET /stream.mjpg?view=mask` | flux de l'algorithme |
| `GET /api/events` | état en temps réel (Server Sent Events) |
| `GET /api/status` | état actuel en JSON |
| `GET /api/snapshot.jpg` | photo brute |
| `GET PUT /api/spots` | places |
| `GET PUT /api/settings` | seuil et lissage |

Documentation interactive : `/docs`
