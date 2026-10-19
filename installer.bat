@echo off
rem Installation de Vision sur ce PC : double-cliquez sur ce fichier.
rem Option : installer.bat --sans-raccourci (ne crée pas le raccourci du Bureau)
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo ===== Installation de Vision =====
echo.

rem 1. Python 3.13
py -3.13 --version >nul 2>&1
if errorlevel 1 (
    echo Python 3.13 est introuvable.
    echo Installez-le depuis https://www.python.org/downloads/ en cochant
    echo « Add python.exe to PATH », puis relancez ce fichier.
    goto erreur
)
echo [1/4] Python 3.13 trouvé.

rem 2. Environnement virtuel (jamais copié d'un autre PC : il contient des chemins absolus)
if not exist ".venv\Scripts\python.exe" (
    echo [2/4] Création de l'environnement Python...
    py -3.13 -m venv .venv
    if errorlevel 1 goto erreur
) else (
    echo [2/4] Environnement Python déjà présent.
)

rem 3. Dépendances
echo [3/4] Installation des dépendances, quelques minutes...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet
if errorlevel 1 goto erreur

rem 4. Configuration et raccourci
if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [4/4] Fichier .env créé : ouvrez-le et collez votre clé ANTHROPIC_API_KEY.
    set ENV_CREE=1
) else (
    echo [4/4] Fichier .env déjà présent, conservé.
)
if /i not "%~1"=="--sans-raccourci" (
    ".venv\Scripts\python.exe" creer_raccourci.py
    if errorlevel 1 goto erreur
)

echo.
echo ===== Installation terminée =====
if defined ENV_CREE echo N'oubliez pas de remplir le fichier .env avant de lancer Vision.
echo Lancez Vision avec le raccourci « Vision » du Bureau.
echo Le premier lancement télécharge le modèle de reconnaissance vocale (environ 500 Mo).
echo.
pause
exit /b 0

:erreur
echo.
echo ===== L'installation a échoué : voir le message ci-dessus =====
pause
exit /b 1
