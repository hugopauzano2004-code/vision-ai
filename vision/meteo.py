"""Météo actuelle et prévisions via Open-Meteo (gratuit, sans clé API)."""

import json
import urllib.parse
import urllib.request

URL_GEOCODAGE = "https://geocoding-api.open-meteo.com/v1/search"
URL_PREVISIONS = "https://api.open-meteo.com/v1/forecast"

# Codes météo WMO utilisés par Open-Meteo.
CODES_METEO = {
    0: "ciel dégagé",
    1: "plutôt dégagé",
    2: "partiellement nuageux",
    3: "couvert",
    45: "brouillard",
    48: "brouillard givrant",
    51: "bruine légère",
    53: "bruine",
    55: "bruine forte",
    56: "bruine verglaçante",
    57: "bruine verglaçante forte",
    61: "pluie faible",
    63: "pluie",
    65: "pluie forte",
    66: "pluie verglaçante",
    67: "pluie verglaçante forte",
    71: "neige faible",
    73: "neige",
    75: "neige forte",
    77: "grains de neige",
    80: "averses faibles",
    81: "averses",
    82: "averses violentes",
    85: "averses de neige",
    86: "averses de neige fortes",
    95: "orage",
    96: "orage avec grêle",
    99: "orage avec forte grêle",
}


def _get_json(url: str, parametres: dict) -> dict:
    requete = f"{url}?{urllib.parse.urlencode(parametres)}"
    with urllib.request.urlopen(requete, timeout=10) as reponse:
        return json.load(reponse)


def meteo(ville: str, jours: int = 3) -> dict:
    """Renvoie la météo actuelle et les prévisions sur `jours` jours (1 à 7)."""
    lieux = _get_json(URL_GEOCODAGE, {"name": ville, "count": 1, "language": "fr"})
    if not lieux.get("results"):
        raise ValueError(f"Ville introuvable : {ville}")
    lieu = lieux["results"][0]

    donnees = _get_json(
        URL_PREVISIONS,
        {
            "latitude": lieu["latitude"],
            "longitude": lieu["longitude"],
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
            "precipitation,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": max(1, min(jours, 7)),
        },
    )

    actuel = donnees["current"]
    quotidien = donnees["daily"]
    return {
        "lieu": ", ".join(p for p in (lieu["name"], lieu.get("admin1"), lieu.get("country")) if p),
        "maintenant": {
            "conditions": CODES_METEO.get(actuel["weather_code"], "inconnu"),
            "temperature_c": actuel["temperature_2m"],
            "ressenti_c": actuel["apparent_temperature"],
            "humidite_pourcent": actuel["relative_humidity_2m"],
            "precipitations_mm": actuel["precipitation"],
            "vent_km_h": actuel["wind_speed_10m"],
        },
        "previsions": [
            {
                "date": quotidien["time"][i],
                "conditions": CODES_METEO.get(quotidien["weather_code"][i], "inconnu"),
                "min_c": quotidien["temperature_2m_min"][i],
                "max_c": quotidien["temperature_2m_max"][i],
                "risque_pluie_pourcent": quotidien["precipitation_probability_max"][i],
            }
            for i in range(len(quotidien["time"]))
        ],
    }
