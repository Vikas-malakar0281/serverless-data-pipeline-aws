"""
assignment-lambda-fun
Triggered by an S3 ObjectCreated event. Reads the uploaded CSV, collects basic
metadata (size, rows, columns) and stores it in DynamoDB. Logs go to CloudWatch.
"""

import csv
import json
import logging
import os
import urllib.parse
from datetime import datetime, timezone

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")

TABLE_NAME = os.environ.get("TABLE_NAME", "FileProcessingMetadata")
table = dynamodb.Table(TABLE_NAME)


def _csv_stats(bucket, key):
    """Stream the CSV from S3 and return (row_count, columns)."""
    body = s3.get_object(Bucket=bucket, Key=key)["Body"]
    lines = (line.decode("utf-8-sig") for line in body.iter_lines())
    reader = csv.reader(lines)

    columns = next(reader, [])
    row_count = sum(1 for _ in reader)
    return row_count, columns


def lambda_handler(event, context):
    logger.info("Received event: %s", json.dumps(event))

    processed = []

    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        size = record["s3"]["object"].get("size", 0)

        item = {
            "file_name": key,  # must match the table's partition key name
            "bucket": bucket,
            "file_size_bytes": size,
            "processed_at": datetime.now(timezone.utc).isoformat(),
        }

        try:
            logger.info("Processing s3://%s/%s", bucket, key)
            row_count, columns = _csv_stats(bucket, key)
            item.update(
                {
                    "row_count": row_count,
                    "column_count": len(columns),
                    "columns": columns,
                    "status": "PROCESSED",
                }
            )
            logger.info("Processed %s: %d rows, %d columns", key, row_count, len(columns))
        except Exception as exc:
            logger.exception("Failed to process s3://%s/%s", bucket, key)
            item.update({"status": "FAILED", "error": str(exc)})

        table.put_item(Item=item)
        processed.append({"file": key, "status": item["status"]})

    return {"statusCode": 200, "body": json.dumps(processed)}
