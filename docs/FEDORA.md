# Fedora

Aube Fracturée est distribuée sous forme de paquet RPM pour Fedora Workstation x86_64.
Le binaire embarque le jeu complet (PCK inclus) : aucune dépendance à un projet Godot local.

## Installation

Télécharge `aube-fracturee-<version>-<release>.fc44.x86_64.rpm` depuis la page
[Releases](https://github.com/stxtxm/aube-fracturee/releases), puis :

```bash
sudo dnf install ./aube-fracturee-*.rpm
```

Un double-clic sur le fichier dans Fichiers ouvre aussi l'application Logiciels.

Lance ensuite **Aube Fracturée** depuis le menu des applications, ou :

```bash
aube-fracturee
```

Désinstallation :

```bash
sudo dnf remove aube-fracturee
```

## Mises à jour

Le jeu interroge `version.json` sur GitHub au démarrage et depuis **Mises à jour**.
Sous Fedora, une nouvelle version est proposée sous forme de RPM complet :

1. le RPM est téléchargé dans `~/.local/share/godot/app_userdata/Aube Fracturée/updates/` ;
2. sa taille et son empreinte SHA-256 sont vérifiées par rapport à `version.json` ;
3. `pkexec dnf install -y --nogpgcheck <rpm>` installe la nouvelle version ;
4. le jeu redémarre avec le bouton **Relancer maintenant**.

Fedora demande le mot de passe administrateur via polkit. Le PCK (delta) n'est pas utilisé
sous Fedora : l'export Android contient des textures ETC2/ASTC incompatibles avec le bureau,
et le RPM remplace proprement l'installation précédente.

Si `pkexec` ou `dnf` n'est pas disponible, le jeu ouvre le RPM avec `xdg-open` ; si
l'ouverture échoue aussi, installe-le manuellement :

```bash
sudo dnf install ./aube-fracturee-*.rpm
```

> Fedora Silverblue et les systèmes ostree ne sont pas pris en charge par l'installation
> automatique. Utilise `rpm-ostree install ./aube-fracturee-*.rpm`, puis redémarre.

## Construire le RPM

Prérequis : Godot 4.7.2 avec les export templates Linux, Docker ou podman, et un export
Linux du jeu.

```bash
# 1. Export Linux (binaire unique, PCK embarqué)
./tools/godot --headless --path . --export-release "Linux" build/linux/aube-fracturee.x86_64

# 2. Construction dans Fedora 44
docker run --rm --security-opt label=disable \
  -v "$PWD:/work" -w /work fedora:44 \
  bash packaging/rpm/build-rpm.sh
```

Le script installe `rpm-build`, `rpmlint`, `desktop-file-utils` et `appstream`, puis :

- lit la version et le build dans `build_info.json` ;
- prépare le binaire, le fichier `.desktop`, les icônes et le metainfo AppStream ;
- lance `rpmbuild`, `desktop-file-validate`, `appstreamcli validate` et `rpmlint` ;
- copie le paquet dans `build/rpm/` et affiche `RPM=…`.

Le fichier produit s'appelle `aube-fracturee-<version>-<build>.fc44.x86_64.rpm`.
La CI écrit `build_info.json` avant la construction. En local, si ce fichier est resté au
build 0, passe la version et le build au conteneur :

```bash
docker run --rm --security-opt label=disable \
  -v "$PWD:/work" -w /work \
  -e GAME_VERSION=0.10.3 -e GAME_BUILD=1 \
  fedora:44 bash packaging/rpm/build-rpm.sh
```

## Icône

`icon.svg` (celle du projet Godot, du menu des applications et du RPM) et les icônes du
lanceur Android sont générées depuis une seule source : `tools/gen_icon.py`. Les PNG sont
versionnés, donc ni la CI ni l'export n'ont besoin d'un rendu SVG. Pour changer l'icône,
modifier les calques du script puis régénérer (le rendu PNG demande `rsvg-convert`, donc on
passe par le conteneur Fedora) :

```bash
docker run --rm --security-opt label=disable -v "$PWD:/work" -w /work \
  fedora:44 python3 tools/gen_icon.py
```

## CI

Le workflow `.github/workflows/release.yml` construit, à chaque push et à chaque tag `vX.Y.Z` :

- l'APK Android et le PCK ;
- l'export Linux et le RPM Fedora ;
- `version.json`, avec `rpm_url`, `rpm_size`, `rpm_sha256` et `rpm_filename`.

Sur un tag, tous les fichiers sont publiés dans la release GitHub. Le RPM est aussi testé
dans un conteneur `fedora:44` neuf (installation, validation desktop/AppStream, lancement
`--headless --quit`).

## Dépannage

| Symptôme | Cause / solution |
|---|---|
| `pkexec: command not found` | Installe `polkit` (`sudo dnf install polkit`). |
| « Installation impossible » | Consulte le message du jeu ; réessaie ou installe le RPM manuellement. |
| Le jeu ne se lance pas | Vérifie les dépendances : `ldd /usr/bin/aube-fracturee`. |
| Pas de mise à jour proposée | Le build installé est peut-être à jour ; vérifie `version.json` sur GitHub. |
| RPM refusé par dnf | Le paquet n'est pas signé ; utilise `--nogpgcheck` (le jeu le fait déjà). |

## Fichiers installés

| Chemin | Contenu |
|---|---|
| `/usr/bin/aube-fracturee` | binaire + PCK embarqué |
| `/usr/share/applications/com.stxtxm.aubefracturee.desktop` | entrée du menu |
| `/usr/share/icons/hicolor/scalable/apps/aube-fracturee.svg` | icône vectorielle |
| `/usr/share/icons/hicolor/256x256/apps/aube-fracturee.png` | icône 256 px |
| `/usr/share/metainfo/com.stxtxm.aubefracturee.metainfo.xml` | métadonnées AppStream |
