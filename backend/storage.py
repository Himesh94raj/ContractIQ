"""A private filesystem or an S3-compatible bucket. Keys never come from filenames."""

import os
from functools import lru_cache

from .db import DATA, ROOT

BUCKET = os.getenv("S3_BUCKET")


@lru_cache
def client():
    import boto3
    from botocore.config import Config

    endpoint = os.getenv("S3_ENDPOINT")
    return boto3.client(
        "s3",
        endpoint_url=endpoint or None,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path" if endpoint else "auto"},
            connect_timeout=5,
            read_timeout=15,
            retries={"max_attempts": 2},
        ),
    )


def put(key, content):
    if BUCKET:
        client().put_object(Bucket=BUCKET, Key=key, Body=content, ContentType="application/pdf")
    else:
        tmp = DATA / (key + ".part")
        tmp.write_bytes(content)
        tmp.replace(DATA / key)


def read(doc):
    if doc.sample:
        return (ROOT / "samples" / f"example-{doc.sample}.pdf").read_bytes()
    if BUCKET:
        return client().get_object(Bucket=BUCKET, Key=doc.id)["Body"].read()
    return (DATA / doc.id).read_bytes()


def remove(key):
    if BUCKET:
        client().delete_object(Bucket=BUCKET, Key=key)
    else:
        (DATA / key).unlink(missing_ok=True)
