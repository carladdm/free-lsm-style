import os

# Variables de prueba ANTES de importar la app. Sin AWS_ENDPOINT_URL: moto intercepta boto3.
os.environ.update(
    {
        "AWS_REGION": "us-east-2",
        "AWS_DEFAULT_REGION": "us-east-2",
        "AWS_ACCESS_KEY_ID": "testing",
        "AWS_SECRET_ACCESS_KEY": "testing",
        "AWS_SESSION_TOKEN": "testing",
        "USERS_TABLE": "Users-test",
        "SCORES_TABLE": "Scores-test",
        "AVATARS_BUCKET": "iam-ready-avatars-test",
        "JWT_SECRET": "secreto-de-test",
        "JWT_EXPIRES_MINUTES": "60",
        "CORS_ORIGINS": "http://localhost:5500",
        # Como en AWS: avatares servidos por CloudFront.
        "AVATARS_CDN_URL": "https://dtest.cloudfront.net",
    }
)
# Vacías (no borradas) para que no se lean de un backend/.env local.
for var in ("AWS_ENDPOINT_URL", "S3_PUBLIC_ENDPOINT"):
    os.environ[var] = ""
os.environ.pop("AWS_PROFILE", None)

import boto3  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from moto import mock_aws  # noqa: E402

from app.config import get_settings  # noqa: E402

TEST_USER = {"name": "Nico", "email": "nico@example.com", "password": "secreta123"}


@pytest.fixture
def aws():
    """Mock de AWS con las tablas y el bucket creados."""
    get_settings.cache_clear()
    s = get_settings()
    with mock_aws():
        ddb = boto3.client("dynamodb", region_name=s.aws_region)
        ddb.create_table(
            TableName=s.users_table,
            KeySchema=[{"AttributeName": "email", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "email", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        ddb.create_table(
            TableName=s.scores_table,
            KeySchema=[
                {"AttributeName": "user_id", "KeyType": "HASH"},
                {"AttributeName": "created_at", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        boto3.client("s3", region_name=s.aws_region).create_bucket(
            Bucket=s.avatars_bucket,
            CreateBucketConfiguration={"LocationConstraint": s.aws_region},
        )
        yield


@pytest.fixture
def client(aws):
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def token(client):
    """Registra y loguea TEST_USER; devuelve el JWT. Requiere /auth/register y /auth/login."""
    r = client.post("/auth/register", json=TEST_USER)
    assert r.status_code == 201, r.text
    r = client.post(
        "/auth/login", json={"email": TEST_USER["email"], "password": TEST_USER["password"]}
    )
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture
def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}
