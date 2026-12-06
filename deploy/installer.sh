#!/usr/bin/env bash
# MIND - installateur. Lance par mind-install.sh une fois le paquet extrait.
# Rejouable sans risque : ne touche jamais aux notes (coffre), aux donnees ni au mot de passe deja en place.
#
# Deux modes (variable MIND_MODE) :
#   serveur  (defaut, serveur neuf)  : installe Docker, protege le systeme, frontal HTTPS Caddy sur 80/443.
#   docker   (serveur qui a deja Docker et d'autres services) : ne modifie pas le systeme, MIND ecoute sur
#            127.0.0.1:MIND_PORT et c'est VOTRE frontal HTTPS qui lui passe les requetes. MIND_DOMAIN obligatoire.
#            Options : MIND_PORT=8100, MIND_RESEAU=<reseau Docker du frontal>, MIND_TRAEFIK=1 (etiquettes Traefik),
#            MIND_FRONTAL=caddy (utiliser le Caddy fourni si les ports 80 et 443 sont libres).
set -Eeuo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DIR="${MIND_DIR:-/opt/mind}"
TEST="${MIND_TEST:-0}"            # 1 = essai hors serveur reel : ni paquets systeme, ni pare-feu, ni cron
ACCES="${MIND_ACCES:-/root/MIND-ACCES.txt}"
LOG="${MIND_LOG:-/var/log/mind-install.log}"
VERSION="$(cat "$SRC/VERSION")"
UIDM=10001
ETAPE="demarrage"
exec > >(tee -a "$LOG") 2>&1

etape() { ETAPE="$1"; printf '\n=== %s - %s ===\n' "$(date '+%H:%M:%S')" "$1"; }
info() { printf '    %s\n' "$*"; }
echec() {
	printf '\n*** ECHEC pendant : %s (ligne %s)\n' "$ETAPE" "$1"
	echo "*** Rien n'est perdu : relancez simplement le script, il reprend ou il s'est arrete."
	echo "*** Journal complet : $LOG"
	exit 1
}
trap 'echec $LINENO' ERR
setenv() {  # setenv CLE VALEUR : ajoute ou remplace une ligne de .env
	grep -v "^$1=" "$DIR/.env" > "$DIR/.env.tmp" 2>/dev/null || true
	printf '%s=%s\n' "$1" "$2" >> "$DIR/.env.tmp"
	chmod 600 "$DIR/.env.tmp"; mv "$DIR/.env.tmp" "$DIR/.env"
}
getenv() { [ -f "$DIR/.env" ] || return 0; sed -n "s/^$1=//p" "$DIR/.env" | tail -1; }

echo "MIND $VERSION - installation du $(date '+%Y-%m-%d %H:%M')"

etape "1/8 Verifications"
[ "$(id -u)" = 0 ] || { echo "Ce script doit etre lance en root."; exit 1; }
case "$(uname -m)" in x86_64 | aarch64) ;; *) echo "Processeur non pris en charge : $(uname -m)"; exit 1 ;; esac
ram=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
libre=$(df -Pm "$(dirname "$DIR")" | awk 'NR==2 {print $4}')
info "memoire : ${ram} Mo - disque libre : ${libre} Mo"
[ "$ram" -ge 1700 ] || { echo "Memoire insuffisante (2 Go au minimum, 8 Go conseilles : offre KVM 2)."; exit 1; }
[ "$libre" -ge 6000 ] || { echo "Espace disque insuffisant (6 Go libres au minimum)."; exit 1; }
[ "$ram" -ge 3500 ] || info "attention : moins de 4 Go de memoire, l'indexation sera lente"
MODE="${MIND_MODE:-$(getenv MIND_MODE)}"
if [ -z "$MODE" ] && [ -n "$(getenv LOGIN_PASSWORD_HASH)" ]; then MODE=serveur; fi  # installation 1.0 existante
if [ -z "$MODE" ] && [ "$TEST" != 1 ]; then
	occupe=""
	if command -v docker >/dev/null 2>&1 && [ -n "$(docker ps -q 2>/dev/null)" ]; then occupe="des conteneurs Docker tournent deja"; fi
	for p in 80 443; do
		if (exec 3<>"/dev/tcp/127.0.0.1/$p") 2>/dev/null; then occupe="${occupe:+$occupe, }le port $p est deja utilise"; fi
	done
	if [ -n "$occupe" ]; then
		echo "Ce serveur heberge deja des services ($occupe)."
		echo "Le mode par defaut est prevu pour un serveur neuf : il active un pare-feu et occupe les ports 80 et 443."
		echo "Pour installer MIND a cote de l'existant, sans toucher au systeme :"
		echo "    MIND_MODE=docker MIND_DOMAIN=mind.votre-domaine.fr bash mind-install.sh"
		echo "Pour forcer malgre tout le mode serveur neuf :  MIND_MODE=serveur bash mind-install.sh"
		exit 1
	fi
fi
MODE="${MODE:-serveur}"
case "$MODE" in serveur | docker) ;; *) echo "MIND_MODE doit valoir serveur ou docker."; exit 1 ;; esac
info "mode : $MODE"
if [ "$TEST" != 1 ] && [ "$MODE" = serveur ]; then command -v apt-get >/dev/null || { echo "Systeme non pris en charge : il faut Ubuntu 24.04 (ou Debian 12)."; exit 1; }; fi

etape "2/8 Logiciels du systeme (2 a 4 minutes)"
if [ "$MODE" = docker ]; then
	docker compose version >/dev/null 2>&1 || { echo "Le mode docker demande Docker et son extension compose deja installes sur ce serveur."; exit 1; }
	manque=""
	for c in git python3 curl setpriv tar; do command -v "$c" >/dev/null 2>&1 || manque="$manque $c"; done
	if [ -n "$manque" ]; then
		command -v apt-get >/dev/null || { echo "Commandes manquantes :$manque. Installez-les puis relancez."; exit 1; }
		info "installation des seuls outils manquants :$manque"
		DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=900 -y -q install --no-install-recommends git python3 curl util-linux
	fi
	info "mode docker : Docker deja present, aucun autre logiciel installe"
elif [ "$TEST" != 1 ]; then
	export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a
	APT="apt-get -o DPkg::Lock::Timeout=900 -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold -y -q"
	$APT update
	$APT install --no-install-recommends ca-certificates curl git cron xz-utils python3 util-linux iproute2 ufw fail2ban python3-systemd unattended-upgrades logrotate
	command -v docker >/dev/null || $APT install docker.io
	docker compose version >/dev/null 2>&1 || $APT install docker-compose-v2 || $APT install docker-compose-plugin
	systemctl enable --now docker cron >/dev/null 2>&1 || true
else
	info "mode essai : etape ignoree"
fi
docker compose version >/dev/null

etape "3/8 Fichiers de MIND dans $DIR"
mkdir -p "$DIR"/{bin,data/auth,data/index,data/modeles,data/etat,caddy/data,caddy/config,sauvegardes}
rm -rf "$DIR/app"
cp -r "$SRC/app" "$DIR/app"
cp "$SRC/deploy/docker-compose.yml" "$SRC/deploy/Caddyfile" "$SRC/VERSION" "$DIR/"
install -m 755 "$SRC/deploy/mind" "$DIR/bin/mind"
[ "$TEST" = 1 ] || ln -sf "$DIR/bin/mind" /usr/local/bin/mind
if [ -d "$DIR/coffre" ]; then
	info "coffre existant conserve tel quel"
else
	cp -r "$SRC/coffre" "$DIR/coffre"
	sed -i "s/^mis_a_jour: .*/mis_a_jour: $(date +%F)/" "$DIR/coffre/00_CARTE.md"
	info "coffre cree avec la structure generique"
fi
getent group mind >/dev/null || groupadd --gid $UIDM mind 2>/dev/null || true
id mind >/dev/null 2>&1 || useradd --uid $UIDM --gid $UIDM --no-create-home --shell /usr/sbin/nologin mind 2>/dev/null || true
chown -R $UIDM:$UIDM "$DIR/coffre" "$DIR/data"
chmod 700 "$DIR/sauvegardes" "$DIR/data/auth"

etape "4/8 Adresse publique"
touch "$DIR/.env"; chmod 600 "$DIR/.env"
domaine="${MIND_DOMAIN:-$(getenv MIND_DOMAIN)}"
if [ -z "$domaine" ]; then
	if [ "$TEST" = 1 ]; then
		domaine=localhost
	elif [ "$MODE" = docker ]; then
		echo "En mode docker, indiquez le nom public que votre frontal HTTPS servira pour MIND :"
		echo "    MIND_MODE=docker MIND_DOMAIN=mind.votre-domaine.fr bash mind-install.sh"
		exit 1
	else
		ip=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)}')
		[ -n "$ip" ] || ip=$(hostname -I | awk '{print $1}')
		h=$(hostname -f 2>/dev/null || hostname)
		for c in "mind.$h" "$h"; do
			for _ in 1 2 3; do
				if getent ahostsv4 "$c" 2>/dev/null | awk '{print $1}' | grep -qx "$ip"; then domaine="$c"; break 2; fi
				sleep 3
			done
		done
		[ -n "$domaine" ] || {
			echo "Aucun nom ne pointe vers ce serveur ($ip) : ni mind.$h ni $h."
			echo "Creez un enregistrement DNS de type A vers $ip, puis relancez :  MIND_DOMAIN=votre.nom bash mind-install.sh"
			exit 1
		}
	fi
fi
setenv MIND_DOMAIN "$domaine"
setenv PUBLIC_URL "https://$domaine"
setenv MIND_MODE "$MODE"
info "adresse : https://$domaine"

# Frontal : Caddy fourni (mode serveur, ou MIND_FRONTAL=caddy) ou frontal existant (mode docker)
frontal="${MIND_FRONTAL:-$(getenv MIND_FRONTAL)}"
[ -n "$frontal" ] || { [ "$MODE" = serveur ] && frontal=caddy || frontal=existant; }
port="${MIND_PORT:-$(getenv MIND_PORT)}"; port="${port:-8100}"
reseau="${MIND_RESEAU:-$(getenv MIND_RESEAU)}"
traefik="${MIND_TRAEFIK:-$(getenv MIND_TRAEFIK)}"
setenv MIND_FRONTAL "$frontal"
if [ "$frontal" = caddy ]; then
	setenv COMPOSE_PROFILES frontal
	setenv COMPOSE_FILE docker-compose.yml
	rm -f "$DIR/docker-compose.local.yml"
else
	setenv MIND_PORT "$port"; setenv MIND_RESEAU "$reseau"; setenv MIND_TRAEFIK "$traefik"
	setenv COMPOSE_PROFILES ""
	setenv COMPOSE_FILE docker-compose.yml:docker-compose.local.yml
	{
		echo "# Genere par l'installateur MIND (mode docker). Relancer l'installateur pour le modifier."
		echo "services:"
		echo "  mind:"
		echo "    ports:"
		echo "      - \"127.0.0.1:$port:8100\""
		if [ -n "$reseau" ]; then
			echo "    networks: [interne, frontal]"
			if [ "$traefik" = 1 ]; then
				echo "    labels:"
				echo "      - \"traefik.enable=true\""
				echo "      - \"traefik.docker.network=$reseau\""
				echo "      - \"traefik.http.routers.mind.rule=Host(\`$domaine\`)\""
				echo "      - \"traefik.http.routers.mind.entrypoints=${MIND_TRAEFIK_ENTREE:-websecure}\""
				echo "      - \"traefik.http.routers.mind.tls=true\""
				[ -z "${MIND_TRAEFIK_RESOLVEUR:-}" ] || echo "      - \"traefik.http.routers.mind.tls.certresolver=$MIND_TRAEFIK_RESOLVEUR\""
				echo "      - \"traefik.http.services.mind.loadbalancer.server.port=8100\""
			fi
			echo "networks:"
			echo "  frontal:"
			echo "    external: true"
			echo "    name: $reseau"
		fi
	} > "$DIR/docker-compose.local.yml"
	info "frontal existant : MIND ecoutera sur 127.0.0.1:$port${reseau:+ et rejoindra le reseau Docker $reseau}"
fi

etape "5/8 Mot de passe et configuration"
if [ -z "$(getenv TZ)" ]; then  # fuseau des dates ecrites dans les notes : celui du serveur, ou Paris si le serveur est en UTC
	tz="${MIND_TZ:-$(cat /etc/timezone 2>/dev/null || true)}"
	case "$tz" in "" | UTC | Etc/UTC | Etc/GMT | GMT) tz="${MIND_TZ:-Europe/Paris}" ;; esac
	setenv TZ "$tz"
fi
[ -n "$(getenv BASE_IMAGE)" ] || setenv BASE_IMAGE "${BASE_IMAGE:-python:3.12-slim}"
[ -n "$(getenv CADDY_IMAGE)" ] || setenv CADDY_IMAGE "${CADDY_IMAGE:-caddy:2}"
[ -n "$(getenv EMBED_THREADS)" ] || setenv EMBED_THREADS "$(n=$(nproc); [ "$n" -gt 4 ] && n=4; echo "$n")"
[ -n "$(getenv MIND_MEM)" ] || setenv MIND_MEM "$(m=$((ram * 6 / 10)); [ "$m" -gt 6000 ] && m=6000; echo "${m}m")"
if [ -z "$(getenv LOGIN_PASSWORD_HASH)" ]; then
	MIND_DIR="$DIR" MIND_ACCES="$ACCES" "$DIR/bin/mind" _initialiser
	info "mot de passe genere : il n'est ecrit que dans $ACCES (jamais dans ce journal)"
else
	info "mot de passe existant conserve"
fi

etape "6/8 Protection du serveur"
if [ "$MODE" = docker ]; then
	info "mode docker : le systeme n'est pas modifie (pare-feu, SSH et mises a jour restent tels que vous les avez regles)"
elif [ "$TEST" != 1 ]; then
	port_ssh=$(sshd -T 2>/dev/null | awk '$1 == "port" {print $2; exit}'); port_ssh=${port_ssh:-22}
	ufw allow "$port_ssh/tcp" >/dev/null; ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; ufw allow 443/udp >/dev/null
	ufw --force enable >/dev/null
	info "pare-feu : seuls les ports $port_ssh (SSH), 80 et 443 sont ouverts"
	cat > /etc/fail2ban/jail.d/mind.local <<EOF
[DEFAULT]
backend = systemd
bantime = 1h
bantime.increment = true
findtime = 10m
maxretry = 4
[sshd]
enabled = true
port = $port_ssh
EOF
	systemctl enable fail2ban >/dev/null 2>&1 || true
	systemctl restart fail2ban || info "attention : fail2ban n'a pas demarre (voir mind diagnostic)"
	printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > /etc/apt/apt.conf.d/20auto-upgrades
	info "fail2ban actif, mises a jour de securite automatiques"
	if [ -s /root/.ssh/authorized_keys ] && [ -d /etc/ssh/sshd_config.d ]; then
		printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\nMaxAuthTries 4\n' > /etc/ssh/sshd_config.d/00-mind.conf
		if sshd -t 2>/dev/null; then
			systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true
			info "SSH : une cle est installee, la connexion par mot de passe est desactivee"
		else
			rm -f /etc/ssh/sshd_config.d/00-mind.conf
		fi
	else
		info "SSH : aucune cle installee, la connexion par mot de passe reste possible (protegee par fail2ban)"
	fi
	if [ "$(swapon --noheadings | wc -l)" = 0 ] && [ ! -e /swapfile ]; then
		if fallocate -l 2G /swapfile 2>/dev/null && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile; then
			echo '/swapfile none swap sw 0 0' >> /etc/fstab
			info "memoire d'appoint (swap) de 2 Go ajoutee"
		else
			rm -f /swapfile
		fi
	fi
	cat > /etc/logrotate.d/mind <<EOF
$DIR/data/auth/journal_coffre.log {
	su mind mind
	monthly
	rotate 12
	compress
	missingok
	notifempty
	copytruncate
}
EOF
else
	info "mode essai : etape ignoree"
fi

etape "7/8 Construction et demarrage (2 a 4 minutes)"
cd "$DIR"
dc() { docker compose --project-directory "$DIR" "$@"; }
if ! dc build mind; then
	info "le depot Docker Hub ne repond pas : nouvel essai avec le miroir de Google"
	setenv BASE_IMAGE mirror.gcr.io/library/python:3.12-slim
	dc build mind
fi
if ! dc up -d; then
	[ "$frontal" = caddy ] || { echo "Demarrage impossible : le port 127.0.0.1:$port est peut-etre pris (MIND_PORT=8101), ou le reseau Docker '$reseau' n'existe pas."; exit 1; }
	info "telechargement de Caddy impossible : nouvel essai avec le miroir de Google"
	setenv CADDY_IMAGE mirror.gcr.io/library/caddy:2
	dc up -d
fi

etape "8/8 Historique, sauvegardes et controle"
g() { setpriv --reuid $UIDM --regid $UIDM --clear-groups env HOME=/tmp git --git-dir="$DIR/historique.git" --work-tree="$DIR/coffre" "$@"; }
if [ ! -d "$DIR/historique.git" ]; then
	mkdir -p "$DIR/historique.git"; chown $UIDM:$UIDM "$DIR/historique.git"
	g init -q
	g config user.name MIND; g config user.email mind@localhost; g config core.quotepath false
	echo '*.tmp-ecriture' > "$DIR/historique.git/info/exclude"; chown $UIDM:$UIDM "$DIR/historique.git/info/exclude"
	info "historique des notes initialise (un enregistrement toutes les 5 minutes s'il y a du nouveau)"
fi
if [ "$TEST" != 1 ] && [ -d /etc/cron.d ]; then
	cat > /etc/cron.d/mind <<EOF
# MIND : historique des notes toutes les 5 minutes, sauvegarde chaque nuit, purge des images inutiles chaque semaine
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
*/5 * * * * root $DIR/bin/mind historique --enregistrer quiet >/dev/null 2>&1
17 3 * * * root $DIR/bin/mind sauvegarde quiet >> /var/log/mind-sauvegarde.log 2>&1
EOF
	[ "$MODE" = docker ] || echo "43 4 * * 0 root docker image prune -f >/dev/null 2>&1" >> /etc/cron.d/mind
	chmod 644 /etc/cron.d/mind
elif [ "$TEST" != 1 ]; then
	info "attention : pas de dossier /etc/cron.d, planifiez vous-meme 'mind historique --enregistrer' et 'mind sauvegarde'"
fi
echo "$VERSION - installe le $(TZ="$(getenv TZ)" date '+%Y-%m-%d %H:%M')" > "$DIR/data/etat/mise_a_jour.txt"
chown -R $UIDM:$UIDM "$DIR/data/etat"
MIND_DIR="$DIR" MIND_ACCES="$ACCES" "$DIR/bin/mind" historique --enregistrer quiet || true
MIND_DIR="$DIR" MIND_ACCES="$ACCES" "$DIR/bin/mind" sauvegarde quiet || true

sante=non; local_ok=non
opt=""; [ "$domaine" = localhost ] && opt="-k"
if [ "$frontal" != caddy ]; then
	for _ in $(seq 1 30); do
		if curl -fsS --max-time 5 "http://127.0.0.1:$port/health" 2>/dev/null | grep -q '"ok"'; then local_ok=oui; break; fi
		sleep 2
	done
	essais=3
else
	essais=60
fi
for _ in $(seq 1 $essais); do
	if curl -fsS $opt --max-time 8 "https://$domaine/health" 2>/dev/null | grep -q '"ok"'; then sante=oui; break; fi
	sleep 4
done

trap - ERR
echo
echo "=================================================================="
if [ "$sante" = oui ]; then
	echo " MIND $VERSION est installe et repond."
elif [ "$frontal" != caddy ] && [ "$local_ok" = oui ]; then
	echo " MIND $VERSION est installe et repond sur ce serveur (127.0.0.1:$port)."
	echo " Il reste a faire pointer VOTRE frontal HTTPS :"
	echo "     https://$domaine  ->  http://127.0.0.1:$port"
	echo " Exemples Caddy, Traefik et Nginx : docs/docker-existant.md du depot MIND."
	echo " Puis :  mind diagnostic"
elif [ "$frontal" != caddy ]; then
	echo " MIND $VERSION est installe mais ne repond pas sur 127.0.0.1:$port :  mind journaux"
else
	echo " MIND $VERSION est installe, mais https://$domaine ne repond pas encore."
	echo " Le certificat peut demander 2 a 3 minutes. Ensuite :  mind diagnostic"
fi
echo
echo " Adresse du connecteur : https://$domaine/mcp"
echo " Mot de passe          : tapez  mind acces  (fichier $ACCES)"
echo " La recherche par le sens s'active seule apres le telechargement"
echo " du modele (2 a 5 minutes) :  mind etat"
echo "=================================================================="
