# Installer MIND sur un serveur qui a déjà Docker

Inutile de louer une machine de plus si vous avez déjà un serveur en ligne avec Docker (par exemple celui qui héberge n8n ou un site). Le mode `docker` ajoute MIND à côté de l'existant.

## Ce que ce mode fait, et ne fait pas

| Fait | Ne fait pas |
|---|---|
| crée `/opt/mind` (programme, coffre, données, sauvegardes) | n'installe pas Docker, n'active aucun pare-feu |
| lance **un** conteneur, `mind`, sans privilège | ne touche ni à SSH, ni aux mises à jour, ni au swap |
| l'expose sur `127.0.0.1:8100` uniquement (pas sur Internet) | n'occupe pas les ports 80 et 443 |
| ajoute la commande `mind` et un fichier `/etc/cron.d/mind` (historique, sauvegarde) | ne modifie aucun de vos conteneurs |

C'est **votre frontal HTTPS** (Caddy, Traefik, Nginx) qui reçoit `https://mind.votre-domaine.fr` et transmet à MIND. Il faut donc :

1. un nom de domaine (ou sous-domaine) qui pointe vers le serveur ;
2. une règle dans votre frontal ;
3. environ 600 Mo de mémoire et 2 Go de disque libres.

## Installation

```bash
curl -fsSL https://raw.githubusercontent.com/Franckgithub37/mind/main/mind-install.sh -o mind-install.sh
MIND_MODE=docker MIND_DOMAIN=mind.votre-domaine.fr bash mind-install.sh
```

Si vous oubliez `MIND_MODE=docker`, le script voit que des conteneurs tournent ou que les ports 80 et 443 sont pris, s'arrête avant toute modification et vous indique cette commande.

Options (à placer devant `bash`, comme `MIND_MODE`) :

| Variable | Rôle | Défaut |
|---|---|---|
| `MIND_DOMAIN` | nom public servi par votre frontal (obligatoire) | |
| `MIND_PORT` | port local d'écoute de MIND | `8100` |
| `MIND_RESEAU` | réseau Docker de votre frontal, que MIND doit rejoindre (frontal en conteneur) | aucun |
| `MIND_TRAEFIK=1` | ajoute les étiquettes Traefik (avec `MIND_RESEAU`) | non |
| `MIND_TRAEFIK_ENTREE` | point d'entrée HTTPS de Traefik | `websecure` |
| `MIND_TRAEFIK_RESOLVEUR` | nom du résolveur de certificats de Traefik | aucun |
| `MIND_FRONTAL=caddy` | utiliser le Caddy fourni avec MIND (ports 80 et 443 libres) | non |
| `MIND_MEM` | plafond de mémoire du conteneur (dans `/opt/mind/.env`) | 60 % de la mémoire, 6 Go au plus |

Les réglages sont mémorisés : pour en changer, relancez la commande avec les nouvelles valeurs.

## Brancher votre frontal

### Caddy installé sur le serveur

```
mind.votre-domaine.fr {
	request_body {
		max_size 4MB
	}
	reverse_proxy 127.0.0.1:8100
}
```

### Caddy ou autre frontal en conteneur

Installez avec `MIND_RESEAU=<réseau du frontal>` (la liste : `docker network ls`). MIND rejoint ce réseau sous le nom `mind` :

```
mind.votre-domaine.fr {
	reverse_proxy mind:8100
}
```

### Traefik (cas du modèle n8n de Hostinger, par exemple)

```bash
MIND_MODE=docker MIND_DOMAIN=mind.votre-domaine.fr MIND_RESEAU=<réseau de Traefik> \
MIND_TRAEFIK=1 MIND_TRAEFIK_RESOLVEUR=<nom du résolveur> bash mind-install.sh
```

Le nom du réseau et celui du résolveur se lisent dans le fichier `docker-compose.yml` de votre Traefik (`certresolver=...`). L'installateur écrit alors ces étiquettes dans `/opt/mind/docker-compose.local.yml` :

```
traefik.enable=true
traefik.docker.network=<réseau>
traefik.http.routers.mind.rule=Host(`mind.votre-domaine.fr`)
traefik.http.routers.mind.entrypoints=websecure
traefik.http.routers.mind.tls=true
traefik.http.routers.mind.tls.certresolver=<résolveur>
traefik.http.services.mind.loadbalancer.server.port=8100
```

Les étiquettes Traefik n'ont pas encore été vérifiées sur un Traefik réel.

### Nginx

```
server {
	listen 443 ssl;
	server_name mind.votre-domaine.fr;
	# ssl_certificate ... ; ssl_certificate_key ... ;
	client_max_body_size 4m;
	location / {
		proxy_pass http://127.0.0.1:8100;
		proxy_set_header Host $host;
		proxy_set_header X-Forwarded-For $remote_addr;
		proxy_set_header X-Forwarded-Proto https;
		proxy_buffering off;
		proxy_read_timeout 300s;
	}
}
```

## Vérifier

```bash
mind diagnostic
```

Le diagnostic contrôle que MIND répond en local, puis que `https://mind.votre-domaine.fr` arrive bien jusqu'à lui. Ensuite : `mind acces`, puis reprenez [installation.md](installation.md) à l'étape 5.

## Points d'attention

- **Sécurité du système** : en mode `docker`, le pare-feu, SSH et les mises à jour restent sous votre responsabilité. MIND n'écoute que sur `127.0.0.1` : il n'est joignable que par votre frontal.
- **Adresse du visiteur** : la limite de tentatives de connexion se base sur l'en-tête `X-Forwarded-For`. Caddy et Traefik le renseignent seuls ; avec Nginx, gardez la ligne `proxy_set_header X-Forwarded-For`.
- **Derrière un relais (Cloudflare, etc.)** : le diagnostic signale que le nom ne pointe pas directement sur le serveur ; c'est attendu.
- **Port déjà pris** : `MIND_PORT=8101`.
- **Mémoire partagée** : baissez `MIND_MEM` dans `/opt/mind/.env` (1500m suffit pour quelques milliers de notes), puis `mind redemarrer`.
- **Désinstaller** : `cd /opt/mind && docker compose down`, puis supprimer `/opt/mind`, `/etc/cron.d/mind`, `/usr/local/bin/mind` et la règle de votre frontal.

## Sans l'installateur (pour les habitués de Docker)

```bash
git clone https://github.com/Franckgithub37/mind /opt/mind-src && cd /opt/mind-src
mkdir -p /opt/mind && cp -r app coffre deploy/docker-compose.yml deploy/Caddyfile /opt/mind/
```

Il reste alors à créer `/opt/mind/.env` (adresse publique, empreinte scrypt du mot de passe), à donner `coffre` et `data` à l'utilisateur 10001, à publier le port et à planifier historique et sauvegarde : c'est exactement ce que fait `deploy/installer.sh`, qu'il est plus sûr d'utiliser.
