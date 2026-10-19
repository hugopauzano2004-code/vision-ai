"""Infos utiles : calculatrice exacte et définitions (Wikipédia)."""

import ast
import json
import operator
import urllib.parse
import urllib.request

URL_RECHERCHE_WIKIPEDIA = "https://fr.wikipedia.org/w/api.php"
URL_RESUME_WIKIPEDIA = "https://fr.wikipedia.org/api/rest_v1/page/summary/"
# Wikimedia demande un User-Agent identifiant l'application.
ENTETES_WIKIPEDIA = {"User-Agent": "VisionAssistant/1.0 (assistant vocal personnel)"}

OPERATEURS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
OPERATEURS_UNAIRES = {ast.UAdd: operator.pos, ast.USub: operator.neg}
PUISSANCE_MAX = 1000  # évite qu'un « 9 puissance 9 puissance 9 » bloque Vision


def calculer(expression: str) -> str:
    """Évalue une expression arithmétique (« 235 * 12 », « (45 + 78) / 3 »...).

    N'accepte que des nombres, des opérateurs et des parenthèses : pas de eval(),
    donc aucun code ne peut être exécuté.
    """
    texte = expression.replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", ".")
    try:
        arbre = ast.parse(texte, mode="eval")
    except SyntaxError:
        raise ValueError(f"Je ne comprends pas l'opération « {expression} ».") from None
    resultat = _evaluer(arbre.body)
    return f"{expression} = {_formater(resultat)}"


def _evaluer(noeud):
    if isinstance(noeud, ast.Constant) and type(noeud.value) in (int, float):
        return noeud.value
    if isinstance(noeud, ast.BinOp) and type(noeud.op) in OPERATEURS:
        gauche, droite = _evaluer(noeud.left), _evaluer(noeud.right)
        if isinstance(noeud.op, ast.Pow) and abs(droite) > PUISSANCE_MAX:
            raise ValueError("Cette puissance est trop grande pour être calculée.")
        try:
            return OPERATEURS[type(noeud.op)](gauche, droite)
        except ZeroDivisionError:
            raise ValueError("Division par zéro : ce calcul n'a pas de résultat.") from None
    if isinstance(noeud, ast.UnaryOp) and type(noeud.op) in OPERATEURS_UNAIRES:
        return OPERATEURS_UNAIRES[type(noeud.op)](_evaluer(noeud.operand))
    raise ValueError("Seuls les nombres, les quatre opérations, les puissances et les parenthèses sont acceptés.")


def definir(terme: str) -> str:
    """Renvoie le résumé de l'article Wikipédia (fr) le plus proche du terme."""
    resultats = _wikipedia(
        URL_RECHERCHE_WIKIPEDIA + "?" + urllib.parse.urlencode(
            {"action": "query", "list": "search", "srsearch": terme, "srlimit": 1, "format": "json"}
        )
    )["query"]["search"]
    if not resultats:
        raise LookupError(f"Aucun article Wikipédia ne correspond à « {terme} ».")
    titre = resultats[0]["title"]
    resume = _wikipedia(URL_RESUME_WIKIPEDIA + urllib.parse.quote(titre.replace(" ", "_")))
    if not resume.get("extract"):
        raise LookupError(f"L'article « {titre} » n'a pas de résumé exploitable.")
    note = " (page d'homonymie : le terme a plusieurs sens)" if resume.get("type") == "disambiguation" else ""
    return f"Article trouvé : « {titre} »{note}. Résumé : {resume['extract']}"


def _wikipedia(url: str) -> dict:
    requete = urllib.request.Request(url, headers=ENTETES_WIKIPEDIA)
    with urllib.request.urlopen(requete, timeout=10) as reponse:
        return json.load(reponse)


def _formater(nombre) -> str:
    if isinstance(nombre, float):
        if nombre.is_integer() and abs(nombre) < 1e15:
            return str(int(nombre))
        return f"{nombre:.10g}"
    return str(nombre)
