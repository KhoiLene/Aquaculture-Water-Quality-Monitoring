import json
import os
from datetime import datetime, timezone
from decimal import Decimal
import boto3

REGION = os.environ.get("AWS_REGION", "us-east-1")
DDB_TABLE = os.environ.get("DDB_TABLE", "PondTelemetry")
S3_BUCKET = os.environ.get("S3_BUCKET", "aquaculture-data-24110028")
SNS_TOPIC_ARN = os.environ.get(
    "SNS_TOPIC_ARN",
    "arn:aws:sns:us-east-1:767780008959:AquacultureAlerts",
)

# Thresholds matching ESP32 firmware (wifi-scan.ino)
PH_MIN = 6.5
PH_MAX = 8.5
DO_MIN = 4.0
TEMP_MAX = 32.0

dynamodb = boto3.resource("dynamodb", region_name=REGION)
table = dynamodb.Table(DDB_TABLE)
s3 = boto3.client("s3", region_name=REGION)
sns = boto3.client("sns", region_name=REGION)


def check_thresholds(payload: dict) -> list[str]:
    alerts = []
    ph = float(payload.get("ph", 7.0))
    do_val = float(payload.get("dissolved_oxygen_mg_l", 5.0))
    temp = float(payload.get("water_temp_c", 28.0))

    if ph < PH_MIN:
        alerts.append(f"pH thap ({ph:.2f} < {PH_MIN})")
    elif ph > PH_MAX:
        alerts.append(f"pH cao ({ph:.2f} > {PH_MAX})")

    if do_val < DO_MIN:
        alerts.append(f"Oxy hoa tan DO thap ({do_val:.2f} < {DO_MIN} mg/L)")

    if temp > TEMP_MAX:
        alerts.append(f"Nhiet do nuoc cao ({temp:.2f} > {TEMP_MAX} C)")

    return alerts


def lambda_handler(event, context):
    # Support both direct IoT Rule JSON event and wrapped test events
    payload = event if isinstance(event, dict) else json.loads(event)

    pond_id = str(payload.get("pond_id", "unknown-pond"))
    timestamp = str(
        payload.get("timestamp")
        or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    alerts = check_thresholds(payload)
    alert_triggered = len(alerts) > 0

    # 1. Put item into DynamoDB PondTelemetry (floats -> Decimal)
    ddb_item = json.loads(json.dumps(payload), parse_float=Decimal)
    ddb_item["pond_id"] = pond_id
    ddb_item["timestamp"] = timestamp
    ddb_item["alert_triggered"] = alert_triggered
    ddb_item["alerts"] = alerts
    table.put_item(Item=ddb_item)

    # 2. Archive raw JSON to S3 raw-data/
    safe_ts = timestamp.replace(":", "-")
    date_prefix = timestamp[:10] if len(timestamp) >= 10 else "unknown-date"
    s3_key = f"raw-data/{pond_id}/{date_prefix}/{safe_ts}.json"
    s3.put_object(
        Bucket=S3_BUCKET,
        Key=s3_key,
        Body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json",
    )

    # 3. Publish alert to SNS if threshold breached
    sns_message_id = None
    if alert_triggered:
        subject = f"[CANH BAO AO NUOI] {pond_id} vuot nguong chat luong nuoc"
        message = (
            f"Canh bao chat luong nuoc tai {pond_id}\n"
            f"Thoi gian: {timestamp}\n"
            f"Chi so do duoc:\n"
            f"  - pH: {payload.get('ph')}\n"
            f"  - DO: {payload.get('dissolved_oxygen_mg_l')} mg/L\n"
            f"  - Nhiet do: {payload.get('water_temp_c')} C\n"
            f"Vi pham nguong:\n"
            + "\n".join(f"  * {a}" for a in alerts)
        )
        resp = sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=subject[:100],
            Message=message,
        )
        sns_message_id = resp.get("MessageId")

    return {
        "statusCode": 200,
        "pond_id": pond_id,
        "timestamp": timestamp,
        "s3_key": s3_key,
        "alert_triggered": alert_triggered,
        "alerts": alerts,
        "sns_message_id": sns_message_id,
    }
