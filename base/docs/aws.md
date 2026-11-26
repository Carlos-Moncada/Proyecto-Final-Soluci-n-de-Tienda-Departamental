# Despliegue de la demo en EC2

La plantilla crea tres t3.micro Amazon Linux 2023 x86_64, tres IPv4 públicas y tres volúmenes gp3 cifrados de 12 GiB. Se eligió micro por la memoria que comparten MongoDB y la API y por la elegibilidad publicada por AWS. Se configura 1 GiB de swap por nodo. La elegibilidad y el saldo dependen de la cuenta, la región y la fecha. Antes de crear la pila revisa **Billing → Credits / Free Tier**, fija una alerta de presupuesto y considera las horas de las tres instancias, EBS, IPv4 y transferencia. [Condiciones de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html) · [Precios de IPv4](https://aws.amazon.com/vpc/pricing/)

## Crear y publicar

Usa Bash (Git Bash en Windows o Linux), OpenSSH, OpenSSL y AWS CLI con una sesión autorizada por tu cuenta. Trabaja desde la raíz del repositorio en la computadora cuya IP pública autorizarás. AWS CLI necesita permisos para administrar esta pila CloudFormation y los recursos EC2 descritos en ella, y para leer el parámetro público de la AMI. Conserva la llave fuera de la carpeta compartida de OneDrive.

1. Selecciona la región con créditos. En **EC2 → Key pairs**, crea un par de claves de esa región y guarda el PEM. Anota el nombre del par y tu IP pública IPv4. Si también hay un profesor remoto, usa en DemoCIDR el rango autorizado para la demostración.
2. Completa estas variables con tus datos. Las dos direcciones de documentación son ejemplos que debes reemplazar.

~~~bash
export AWS_DEFAULT_REGION=us-east-1
export STACK=poolga-demo
export KEY_NAME=mi-par-ec2
export KEY_FILE="$HOME/.ssh/mi-par-ec2.pem"
export ADMIN_CIDR=203.0.113.10/32
export DEMO_CIDR=203.0.113.10/32
aws sts get-caller-identity
aws cloudformation validate-template --template-body file://infra/aws.json
aws cloudformation deploy --stack-name "$STACK" --template-file infra/aws.json \
  --parameter-overrides "Llave=$KEY_NAME" "AdminCIDR=$ADMIN_CIDR" "DemoCIDR=$DEMO_CIDR"
bash infra/publicar.sh
~~~

El script espera la inicialización de las máquinas, copia el código por SSH y ejecuta únicamente el perfil de cada nodo. Conserva los secretos del despliegue en `.local/aws-<pila>/` para admitir posteriores actualizaciones. El certificado TLS autofirmado de la demo se obtiene por SSH y queda en esa misma carpeta. La clave privada del certificado queda en el nodo de catálogo. Si CloudFormation devuelve un error, consulta los eventos de la pila. Si falla cloud-init, revisa `/var/log/cloud-init-output.log` por SSH. Los nodos requieren salida HTTPS para descargar las imágenes y las dependencias.

3. Consulta las IP con `aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].Outputs' --output table`. Abre `https://IP_CATALOGO/catalogo/docs`, `/carrito/docs` y `/ordenes/docs`. Usa el certificado de la demo para verificar HTTPS en el cliente. El script comprueba los tres health checks con `curl --cacert`. Guarda la salida y la hora para acreditar el despliegue.
4. Para administrar un nodo usa `ssh -i "$KEY_FILE" ec2-user@IP_DEL_NODO` desde la IP permitida. En `~/tienda`, usa `sudo docker compose ps` y `sudo docker compose logs --tail 40`. Para inspeccionar PostgreSQL desde el nodo de órdenes usa `sudo docker compose exec postgres psql -U tienda -d tienda`. Las bases carecen de puertos publicados.

## Retirar recursos al terminar

Exporta primero las evidencias que debas conservar. Eliminar la pila destruye las instancias y sus datos. Tras terminar tu demostración y confirmar que puedes descartarlos:

~~~bash
aws cloudformation delete-stack --stack-name "$STACK"
aws cloudformation wait stack-delete-complete --stack-name "$STACK"
~~~

Comprueba en EC2 que las tres instancias estén terminadas y que sus volúmenes se hayan eliminado. El par de claves preexistente pertenece a la cuenta. En Cost Explorer revisa los cargos cuando se actualicen. El despliegue real y la retirada necesitan verificarse en la cuenta del equipo.
