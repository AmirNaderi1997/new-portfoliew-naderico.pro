#!/usr/bin/env bash
# Push the proxy's app code and Jarvis settings to the VPS, then rebuild the container.
#
#   proxy/deploy/update-vps.sh root@HOST path/to/ssh_key path/to/local.env
#
# local.env must hold Jarvis_API_KEY and Jarvis_base_url (or JARVIS_API_KEY /
# JARVIS_BASE_URL), and may hold AVALAI_API_KEY (and AVALAI_BASE_URL) for motion text.
# Keys travel over stdin to a 0600 file and are never printed.
set -euo pipefail

HOST=${1:?usage: update-vps.sh user@host ssh_key local.env}
KEY=${2:?ssh key path}
LOCAL_ENV=${3:?local env file}
HERE=$(cd "$(dirname "$0")/.." && pwd)
# Validate the exact reviewed source and media before contacting production or
# reading provider credentials. This is local/stdlib-only and fails closed.
python3 "$HERE/../scripts/check-motion-release.py"
SSH=(ssh -i "$KEY" -o ControlMaster=no -o ControlPath=none -o IdentitiesOnly=yes -o ConnectTimeout=20 "$HOST")

read_var() { grep -iE "^$1=" "$LOCAL_ENV" | tail -1 | cut -d= -f2- | tr -d '\r' || true; }
JKEY=$(read_var JARVIS_API_KEY)
JURL=$(read_var JARVIS_BASE_URL)
[ -n "$JKEY" ] || { echo "No Jarvis API key in $LOCAL_ENV" >&2; exit 1; }
JURL=${JURL:-https://api.jarvis.you/v1}

DIR=$("${SSH[@]}" "docker ps -qf label=com.docker.compose.service=art-proxy | head -1 | xargs -r docker inspect --format '{{ index .Config.Labels \"com.docker.compose.project.working_dir\" }}'")
[ -n "$DIR" ] || { echo "art-proxy container not found on $HOST" >&2; exit 1; }
echo "Compose directory on VPS: $DIR"

echo "Copying app code"
tar -C "$HERE" -czf - app Dockerfile docker-compose.yml requirements.txt | "${SSH[@]}" "cd '$DIR' && tar -xzf -"

echo "Updating Jarvis settings in $DIR/.env"
printf 'JARVIS_API_KEY=%s\nJARVIS_BASE_URL=%s\n' "$JKEY" "$JURL" | "${SSH[@]}" "set -e; cd '$DIR'
  umask 077; cat > .jarvis.new
  grep -vE '^JARVIS_(API_KEY|BASE_URL|PROXY_URL)=' .env > .env.tmp || true
  cat .jarvis.new >> .env.tmp; rm -f .jarvis.new
  # Route Jarvis through the private xray SOCKS endpoint only if the VPS cannot reach it directly.
  code=\$(curl -s -o /dev/null -m 15 -w '%{http_code}' '$JURL/models' || true)
  echo \"Direct Jarvis reachability from VPS: HTTP \$code\"
  if [ \"\$code\" = 000 ]; then
    echo 'JARVIS_PROXY_URL=socks5://xray:1080' >> .env.tmp
    echo 'Using the xray SOCKS proxy for Jarvis'
  fi
  chmod 600 .env.tmp && mv .env.tmp .env"

AKEY=$(read_var AVALAI_API_KEY)
AURL=$(read_var AVALAI_BASE_URL)
if [ -n "$AKEY" ]; then
  echo "Updating AvalAI settings in $DIR/.env"
  printf 'AVALAI_API_KEY=%s\nAVALAI_BASE_URL=%s\n' "$AKEY" "${AURL:-https://api.avalai.ir/v1}" | "${SSH[@]}" "set -e; cd '$DIR'
    umask 077; cat > .avalai.new
    grep -vE '^AVALAI_(API_KEY|BASE_URL)=' .env > .env.tmp || true
    cat .avalai.new >> .env.tmp; rm -f .avalai.new
    chmod 600 .env.tmp && mv .env.tmp .env"
fi

echo "Adding motion defaults only where absent"
"${SSH[@]}" "set -e; cd '$DIR'; umask 077
  for setting in MOTION_TEXT_PROVIDER=avalai JARVIS_MOTION_MODEL=CLAUDE_OPUS_5_5 JARVIS_MOTION_FALLBACK_MODEL=CLAUDE_SONNET_5_5 AVALAI_MOTION_MODEL=claude-opus-5-5 AVALAI_MOTION_FALLBACK_MODEL=claude-sonnet-5-5 AVALAI_MOTION_CLASSIFIER_MODEL=claude-haiku-5-5 AVALAI_MOTION_REVIEWER_MODEL=claude-sonnet-5-5 MOTION_MAX_CREDITS_PER_VIDEO=120 MOTION_RATE_PER_DAY=3 MOTION_GLOBAL_DAILY_CAP=30 MOTION_MAX_CONCURRENT=1 MOTION_MAX_QUEUED=5 MOTION_RENDER_TIMEOUT_S=180 MOTION_WORK_DIR=/data/motion-work MOTION_AUDIO_ENABLED=1 MOTION_MUSIC_MODEL=auto MOTION_SONG_MAX_CER=0.40; do
    name=\${setting%%=*}
    grep -q \"^\${name}=\" .env || printf '%s\\n' \"\$setting\" >> .env
  done
  grep -q '^MOTION_IP_SALT=' .env || printf 'MOTION_IP_SALT=%s\\n' \"\$(openssl rand -hex 32)\" >> .env
  # AvalAI replaces Sarovi and leads the motion text roles; Jarvis stays as the fallback.
  sed -i 's#^MOTION_TEXT_PROVIDER=jarvis\$#MOTION_TEXT_PROVIDER=avalai#' .env
  # Report (never print) whether the AvalAI key is set.
  if grep -qE '^AVALAI_API_KEY=.+' .env; then echo 'AvalAI key present: motion text uses AvalAI first'; else echo 'No AVALAI_API_KEY: motion text stays on Jarvis'; fi
  chmod 600 .env"

echo "Rebuilding art-proxy"
"${SSH[@]}" "cd '$DIR' && DOCKER_BUILDKIT=0 COMPOSE_BAKE=false docker compose up -d --build art-proxy && sleep 5 && docker compose ps art-proxy"

echo "Read-only health check (no paid generations)"
"${SSH[@]}" "curl -fsS --max-time 15 http://127.0.0.1:8788/health"
