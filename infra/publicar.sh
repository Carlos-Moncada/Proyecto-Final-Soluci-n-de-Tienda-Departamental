#!/usr/bin/env bash
# Ejecutar desde la raíz con Bash, AWS CLI, ssh, scp y una pila CREATE_COMPLETE.
set -euo pipefail
: "${STACK:?Nombre de pila}" "${KEY_FILE:?Ruta local de llave privada}"
umask 077
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/app.tgz "$tmp"/env; rmdir "$tmp"' EXIT
tar czf "$tmp/app.tgz" app compose.yaml requirements.txt Dockerfile .dockerignore infra/nginx.template infra/tienda
# Conservar los secretos entre despliegues. El directorio .local está excluido de Git.
mkdir -p ".local/aws-$STACK"
secret=".local/aws-$STACK"
for key in internal admin postgres; do
  if [[ ! -s "$secret/$key" ]]; then openssl rand -hex 32 > "$secret/$key"; fi
done
for role in Carrito Ordenes Catalogo; do
  ip=$(aws cloudformation describe-stacks --stack-name "$STACK" --query "Stacks[0].Outputs[?OutputKey=='$role'].OutputValue | [0]" --output text)
  host="ec2-user@$ip"
  opts=(-i "$KEY_FILE" -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new)
  cat > "$tmp/env" <<EOF
POSTGRES_PASSWORD=$(if [[ $role == Ordenes ]]; then cat "$secret/postgres"; else openssl rand -hex 32; fi)
ADMIN_TOKEN=$(if [[ $role == Catalogo ]]; then cat "$secret/admin"; else openssl rand -hex 32; fi)
INTERNAL_TOKEN=$(if [[ $role != Catalogo ]]; then cat "$secret/internal"; else openssl rand -hex 32; fi)
CATALOGO_URL=http://10.64.1.11:8101
CARRITO_URL=http://10.64.1.12:8102
ORDENES_URL=http://10.64.1.13:8103
BIND_CATALOGO=10.64.1.11
BIND_CARRITO=10.64.1.12
BIND_ORDENES=10.64.1.13
GATEWAY_BIND=0.0.0.0:443
LISTEN_OPTIONS=ssl
TLS_CONFIG=ssl_certificate /run/tienda/demo.crt; ssl_certificate_key /run/tienda/demo.key;
EOF
  ssh "${opts[@]}" "$host" 'mkdir -p -m 700 tienda && sudo cloud-init status --wait'
  scp "${opts[@]}" "$tmp/app.tgz" "$host:tienda/app.tgz"
  scp "${opts[@]}" "$tmp/env" "$host:tienda/.env"
  ssh "${opts[@]}" "$host" "cd tienda && chmod 600 .env && tar xzf app.tgz && if [ '$role' = Catalogo ]; then openssl req -x509 -newkey rsa:2048 -nodes -days 14 -subj /CN=$ip -addext subjectAltName=IP:$ip -keyout infra/demo.key -out infra/demo.crt; fi && sudo docker compose --profile ${role,,} up -d --build"
  if [[ $role == Catalogo ]]; then
    scp "${opts[@]}" "$host:tienda/infra/demo.crt" "$secret/demo.crt"
    for service in catalogo carrito ordenes; do
      curl --fail --retry 20 --retry-all-errors --retry-delay 2 --connect-timeout 4 --cacert "$secret/demo.crt" "https://$ip/$service/health"
    done
  fi
done
