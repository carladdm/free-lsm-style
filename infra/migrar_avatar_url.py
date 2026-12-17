"""Cambia el dominio de avatar_url en la tabla Users.

Se usa cuando cambia el dominio público de los avatares (por ejemplo, de API Gateway
a CloudFront): cada usuario guarda la URL completa de su foto, así que sin migrar
las fotos viejas dejan de verse.

Por defecto solo muestra qué cambiaría. Con --aplicar escribe en DynamoDB.

    python infra/migrar_avatar_url.py --tabla free-lsm-style-Users \
        --desde https://viejo.example.com --hacia https://d123.cloudfront.net [--aplicar]
"""

import argparse

import boto3
from botocore.exceptions import ClientError


def migrar(tabla, desde: str, hacia: str, aplicar: bool) -> tuple[int, int]:
    desde, hacia = desde.rstrip("/") + "/", hacia.rstrip("/") + "/"
    cambiados = sin_cambio = 0
    kwargs = {"ProjectionExpression": "email, avatar_url"}
    while True:
        pagina = tabla.scan(**kwargs)
        for item in pagina["Items"]:
            viejo = item.get("avatar_url")
            if not viejo or not viejo.startswith(desde):
                sin_cambio += 1
                continue
            nuevo = hacia + viejo[len(desde):]
            print(f"{item['email']}: {viejo} -> {nuevo}")
            if aplicar:
                try:
                    # Solo si nadie cambió el avatar mientras tanto.
                    tabla.update_item(
                        Key={"email": item["email"]},
                        UpdateExpression="SET avatar_url = :nuevo",
                        ConditionExpression="avatar_url = :viejo",
                        ExpressionAttributeValues={":nuevo": nuevo, ":viejo": viejo},
                    )
                except ClientError as e:
                    if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                        raise
                    print("  (cambió mientras tanto, se deja como está)")
                    continue
            cambiados += 1
        if "LastEvaluatedKey" not in pagina:
            return cambiados, sin_cambio
        kwargs["ExclusiveStartKey"] = pagina["LastEvaluatedKey"]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tabla", required=True)
    p.add_argument("--desde", required=True, help="Dominio viejo, con https://")
    p.add_argument("--hacia", required=True, help="Dominio nuevo, con https://")
    p.add_argument("--region", default=None)
    p.add_argument("--aplicar", action="store_true", help="Escribir los cambios (si no, solo muestra)")
    a = p.parse_args()
    tabla = boto3.resource("dynamodb", region_name=a.region).Table(a.tabla)
    cambiados, sin_cambio = migrar(tabla, a.desde, a.hacia, a.aplicar)
    accion = "Migrados" if a.aplicar else "A migrar (sin --aplicar no se escribe nada)"
    print(f"{accion}: {cambiados} | sin cambio: {sin_cambio}")


if __name__ == "__main__":
    main()
