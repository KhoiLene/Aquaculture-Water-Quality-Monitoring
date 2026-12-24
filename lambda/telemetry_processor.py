import json
from datetime import datetime, timezone
from decimal import Decimal
import boto3

REGION = "us-east-1"
DDB_TABLE = "PondTelemetry"
S3_BUCKET = "aquaculture-data-24110028"
SNS_TOPIC_ARN = "arn:aws:sns:us-east-1:767780008959:AquacultureAlerts"

PH_MIN, PH_MAX = 6.5, 8.5
DO_MIN = 4.0
TEMP_MAX = 32.0

table = boto3.resource("dynamodb", region_name=REGION).Table(DDB_TABLE)
s3 = boto3.client("s3", region_name=REGION)
sns = boto3.client("sns", region_name=REGION)


def check_alerts(data: dict) -> list[str]:
    """Kiem tra cac chi so pH, DO, nhiet do va tra ve danh sach canh bao."""
    alerts = []
    ph = float(data.get("ph", 7.0))
    do_val = float(data.get("dissolved_oxygen_mg_l", 5.0))
    temp = float(data.get("water_temp_c", 28.0))

    if ph < PH_MIN or ph > PH_MAX:
        alerts.append(f"pH ngoai nguong ({ph:.2f}, chuan {PH_MIN}-{PH_MAX})")
    if do_val < DO_MIN:
        alerts.append(f"DO thap ({do_val:.2f} < {DO_MIN} mg/L)")
    if temp > TEMP_MAX:
        alerts.append(f"Nhiet do cao ({temp:.2f} > {TEMP_MAX} C)")
    return alerts


def save_to_dynamodb(data: dict, pond_id: str, ts: str, alerts: list[str]) -> None:
    """Luu ban ghi moi nhat vao DynamoDB (chuyen float sang Decimal)."""
    item = json.loads(json.dumps(data), parse_float=Decimal)
    item.update({
        "pond_id": pond_id,
        "timestamp": ts,
        "alert_triggered": len(alerts) > 0,
        "alerts": alerts,
    })
    table.put_item(Item=item)


def save_to_s3(data: dict, pond_id: str, ts: str) -> str:
    """Luu du lieu JSON tho len S3 theo ngay."""
    s3_key = f"raw-data/{pond_id}/{ts[:10]}/{ts.replace(':', '-')}.json"
    s3.put_object(
        Bucket=S3_BUCKET,
        Key=s3_key,
        Body=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json",
    )
    return s3_key


def send_sns_alert(data: dict, pond_id: str, ts: str, alerts: list[str]) -> str:
    """Gui email canh bao qua SNS khi co chi so vuot nguong."""
    message = (
        f"Canh bao ao {pond_id} luc {ts}\n"
        f"- pH: {data.get('ph')}\n"
        f"- DO: {data.get('dissolved_oxygen_mg_l')} mg/L\n"
        f"- Nhiet do: {data.get('water_temp_c')} C\n"
        f"Chi tiet: {', '.join(alerts)}"
    )
    resp = sns.publish(
        TopicArn=SNS_TOPIC_ARN,
        Subject=f"[CANH BAO] {pond_id} vuot nguong"[:100],
        Message=message,
    )
    return resp.get("MessageId")


def lambda_handler(event, context):
    data = event if isinstance(event, dict) else json.loads(event)
    pond_id = str(data.get("pond_id", "unknown-pond"))
    ts = str(data.get("timestamp") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))

    alerts = check_alerts(data)
    save_to_dynamodb(data, pond_id, ts, alerts)
    s3_key = save_to_s3(data, pond_id, ts)
    sns_id = send_sns_alert(data, pond_id, ts, alerts) if alerts else None

    return {
        "statusCode": 200,
        "pond_id": pond_id,
        "timestamp": ts,
        "s3_key": s3_key,
        "alert_triggered": len(alerts) > 0,
        "alerts": alerts,
        "sns_message_id": sns_id,
    }
