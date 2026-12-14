"""Crea en LocalStack las tablas Users y Scores y el bucket de avatares (con CORS y lectura pública).

Idempotente: se puede correr varias veces. Solo usa boto3 y variables de entorno, sin depender
del código del backend. En docker compose lo corre el servicio `localstack-init` al levantar.

A mano (con LocalStack en localhost:4566 y las variables de backend/.env cargadas):

    AWS_ENDPOINT_URL=http://localhost:4566 python infra/init_localstack.py
"""

import json
import os
import sys

import boto3
from botocore.exceptions import ClientError


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name) or default
    if not value:
        sys.exit(f"Falta la variable de entorno {name}")
    return value


def create_table(ddb, name: str, key_schema: list[dict], attributes: list[dict]) -> None:
    try:
        ddb.create_table(
            TableName=name,
            KeySchema=key_schema,
            AttributeDefinitions=attributes,
            BillingMode="PAY_PER_REQUEST",
        )
        ddb.get_waiter("table_exists").wait(TableName=name)
        print(f"tabla {name}: creada")
    except ClientError as e:
        if e.response["Error"]["Code"] != "ResourceInUseException":
            raise
        print(f"tabla {name}: ya existía")


def create_bucket(s3, name: str, region: str, cors_origins: list[str]) -> None:
    try:
        kwargs = {"Bucket": name}
        if region != "us-east-1":
            kwargs["CreateBucketConfiguration"] = {"LocationConstraint": region}
        s3.create_bucket(**kwargs)
        print(f"bucket {name}: creado")
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            raise
        print(f"bucket {name}: ya existía")

    # CORS: la web hace PUT a la pre-signed URL y GET del avatar.
    s3.put_bucket_cors(
        Bucket=name,
        CORSConfiguration={
            "CORSRules": [
                {
                    "AllowedOrigins": cors_origins or ["*"],
                    "AllowedMethods": ["PUT", "GET"],
                    "AllowedHeaders": ["*"],
                    "MaxAgeSeconds": 3000,
                }
            ]
        },
    )
    # En AWS los avatares se sirven por CloudFront; en local, lectura pública de avatars/*.
    s3.put_bucket_policy(
        Bucket=name,
        Policy=json.dumps(
            {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Principal": "*",
                        "Action": "s3:GetObject",
                        "Resource": f"arn:aws:s3:::{name}/avatars/*",
                    }
                ],
            }
        ),
    )
    print(f"bucket {name}: CORS ({', '.join(cors_origins) or '*'}) y lectura pública de avatars/*")


def main() -> None:
    endpoint = os.environ.get("AWS_ENDPOINT_URL")
    if not endpoint:
        sys.exit("AWS_ENDPOINT_URL vacía: este script es solo para LocalStack.")

    region = env("AWS_REGION")
    cors_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]

    ddb = boto3.client("dynamodb", region_name=region, endpoint_url=endpoint)
    s3 = boto3.client("s3", region_name=region, endpoint_url=endpoint)

    create_table(
        ddb,
        env("USERS_TABLE"),
        [{"AttributeName": "email", "KeyType": "HASH"}],
        [{"AttributeName": "email", "AttributeType": "S"}],
    )
    create_table(
        ddb,
        env("SCORES_TABLE"),
        [
            {"AttributeName": "user_id", "KeyType": "HASH"},
            {"AttributeName": "created_at", "KeyType": "RANGE"},
        ],
        [
            {"AttributeName": "user_id", "AttributeType": "S"},
            {"AttributeName": "created_at", "AttributeType": "S"},
        ],
    )
    create_bucket(s3, env("AVATARS_BUCKET"), region, cors_origins)


if __name__ == "__main__":
    main()
