# Logos des opérateurs
Déposer les fichiers PNG officiels autorisés pour l'identification des opérateurs dans WariMara :
- orange-money.png — Orange Mali : https://www.orangemali.com/fr/presentation-orange-money.html (image : https://www.orangemali.com/particuliers/resources/img/logo-orange-money2_3.png ; version claire sur fond sombre).
- moov-money.png — Moov Africa Mali : https://www.moov-africa.ml/particulier/mobile/Pages/MoovMoney.aspx
- wave.png — Wave : https://www.wave.com/fr/
Ne pas utiliser les logos d'un autre pays ou d'une autre société Wave. Les actifs graphiques appartiennent à leurs titulaires. Aucun partenariat ou agrément n'est revendiqué. En l'absence de PNG, l'interface utilise les initiales. Les images sont servies localement; ne pas intégrer de hotlink ou de traqueur.

Le script optionnel `scripts/install-operator-logos.ps1` télécharge le logo Orange Mali et les icônes publiées par les développeurs des applications Moov Money Mali et Wave (Google Play), en vérifiant la signature PNG. Ces deux icônes sont des actifs d'application, pas des chartes graphiques certifiées pour une utilisation commerciale. Les sources et URLs exactes sont dans le script. Vérifier les droits et l'apparence avant publication; aucune requête à ces URLs à l'exécution de WariMara. Si la source échoue, conserver les initiales ou placer un PNG autorisé manuellement.

Les PNG téléchargés sont ignorés par Git tant que leur redistribution n’est pas validée. Pour un déploiement, fournir les fichiers autorisés dans le contexte de build frontend; sans ces fichiers, les initiales restent affichées.

## Correction Orange Money
L'icône carrée publiée par Orange SA sur la fiche [Orange Money Afrique](https://play.google.com/store/apps/details?id=com.orange.orangemoneyafrique) (service incluant le Mali) est désormais la source principale d'orange-money.png; le visuel Orange Mali reste la source de secours. Le script Windows PowerShell décode les fichiers image compatibles System.Drawing et les réencode en PNG, conserve le fichier précédent si les deux sources échouent et retourne un code d'erreur explicite. Pour ne pas modifier les logos Moov Money et Wave déjà installés :

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install-operator-logos.ps1 -Operator orange
```

Recompiler le frontend après installation. Aucune modification des cartes, ni dépendance réseau à l'exécution. Les images restent locales et non redistribuées par Git; vérifier les droits avant publication.
