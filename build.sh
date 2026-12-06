#!/usr/bin/env bash
# Fabrique dist/mind-install.sh : un seul fichier autonome (amorce + paquet compresse, verifie par empreinte).
set -euo pipefail
cd "$(dirname "$0")"
V=$(cat VERSION); mkdir -p dist; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
find app coffre deploy -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
mkdir "$T/src"; cp -r VERSION app coffre deploy "$T/src/"
python3 outils_build.py "$T"/src/app/mind/*.py
tar -C "$T/src" --sort=name --mtime='2026-12-06 00:00Z' --owner=0 --group=0 --numeric-owner -cf "$T/p.tar" VERSION app coffre deploy
xz -9e -T1 -c "$T/p.tar" > "$T/p.tar.xz"
S=$(sha256sum "$T/p.tar.xz" | cut -d' ' -f1)
{
cat <<AMORCE
#!/usr/bin/env bash
# ======================================================================
#  MIND $V - installation de votre second cerveau sur un serveur neuf
# ======================================================================
#  Serveur : Ubuntu 24.04, 8 Go de memoire conseilles (Hostinger KVM 2).
#  Usage   : en root, sur le serveur :   bash mind-install.sh
#  Serveur qui a deja Docker et d'autres services (rien n'est modifie) :
#            MIND_MODE=docker MIND_DOMAIN=mind.votre-domaine.fr bash mind-install.sh
#  Documentation : https://github.com/Franckgithub37/mind
#  Duree   : 5 a 10 minutes, sans aucune question.
#  Effets  : Docker, pare-feu, HTTPS automatique, MIND dans /opt/mind.
#  A la fin : tapez  mind acces  pour lire l'adresse et le mot de passe.
#  Rejouable : ne touche jamais aux notes ni au mot de passe existants.
#  Ce fichier ne contient aucun secret : le mot de passe est cree sur
#  votre serveur au moment de l'installation.
# ======================================================================
set -Eeuo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
[ "\$(id -u)" = 0 ] || { echo "A lancer en root :  sudo bash \$0"; exit 1; }
T=\$(mktemp -d /tmp/mind-install.XXXXXX); COMPLET=0
fin() {
	rm -rf "\$T"
	[ "\$COMPLET" = 1 ] && return
	echo "Le fichier d'installation est incomplet ou abime (copier-coller tronque ?)."
	echo "Recopiez-le en entier, de la premiere a la derniere ligne, puis relancez."
}
trap fin EXIT
base64 -d > "\$T/p.tar.xz" 2>/dev/null <<'__MIND_PAQUET__' || true
AMORCE
base64 -w 100 "$T/p.tar.xz"
cat <<AMORCE
__MIND_PAQUET__
echo "$S  \$T/p.tar.xz" | sha256sum -c --quiet 2>/dev/null || exit 1
COMPLET=1
if command -v xz >/dev/null 2>&1; then
	tar -xJf "\$T/p.tar.xz" -C "\$T"
else
	python3 -c 'import lzma, sys, tarfile; tarfile.open(fileobj=lzma.open(sys.argv[1])).extractall(sys.argv[2])' "\$T/p.tar.xz" "\$T"
fi
bash "\$T/deploy/installer.sh"
# fin du fichier mind-install.sh
AMORCE
} > dist/mind-install.sh
chmod +x dist/mind-install.sh
bash -n dist/mind-install.sh
cp dist/mind-install.sh mind-install.sh
cp dist/mind-install.sh skill/mind-installation/mind-install.sh
cp docs/securite.md docs/depannage.md docs/fonctionnement.md docs/docker-existant.md docs/utilisation.md skill/mind-installation/references/
printf 'mind-install.sh : %s octets - sha256 %s\n' "$(wc -c < dist/mind-install.sh)" "$(sha256sum dist/mind-install.sh | cut -d' ' -f1)"
