"""Crea en LocalStack las tablas Users y Scores y el bucket de avatares (con CORS y lectura pública).

Idempotente: se puede correr varias veces.

    docker compose exec api python scripts/init_localstack.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from botocore.exceptions import ClientError  # noqa: E402

from app.aws import dynamodb_resource, s3_client  # noqa: E402
from app.config import get_settings  # noqa: E402


def create_table(name: str, key_schema: list[dict], attributes: list[dict]) -> None:
    client = dynamodb_resource().meta.client
    try:
        client.create_table(
            TableName=name,
            KeySchema=key_schema,
            AttributeDefinitions=attributes,
            BillingMode="PAY_PER_REQUEST",
        )
        client.get_waiter("table_exists").wait(TableName=name)
        print(f"tabla {name}: creada")
    except ClientError as e:
        if e.response["Error"]["Code"] != "ResourceInUseException":
            raise
        print(f"tabla {name}: ya existía")


def create_bucket(name: str, region: str, cors_origins: list[str]) -> None:
    s3 = s3_client()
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
    s = get_settings()
    if not s.aws_endpoint_url:
        sys.exit("AWS_ENDPOINT_URL vacía: este script es solo para LocalStack.")

    create_table(
        s.users_table,
        [{"AttributeName": "email", "KeyType": "HASH"}],
        [{"AttributeName": "email", "AttributeType": "S"}],
    )
    create_table(
        s.scores_table,
        [
            {"AttributeName": "user_id", "KeyType": "HASH"},
            {"AttributeName": "created_at", "KeyType": "RANGE"},
        ],
        [
            {"AttributeName": "user_id", "AttributeType": "S"},
            {"AttributeName": "created_at", "AttributeType": "S"},
        ],
    )
    create_bucket(s.avatars_bucket, s.aws_region, s.cors_origins)


if __name__ == "__main__":
    main()
