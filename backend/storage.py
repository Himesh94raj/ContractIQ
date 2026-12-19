"""A private filesystem or an S3-compatible bucket. Keys never come from filenames."""

import os
from functools import lru_cache

from .db import DATA, ROOT

BUCKET = os.getenv("S3_BUCKET")


@lru_cache
def client():
    import boto3

    return boto3.client("s3", endpoint_url=os.getenv("S3_ENDPOINT") or None)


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
