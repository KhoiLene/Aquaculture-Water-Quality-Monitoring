# Kiến trúc hệ thống Giám sát Chất lượng Nước Ao Nuôi (Aquaculture Water Quality Monitoring)

- **AWS Account ID:** `7677-8000-8959`
- **Region:** `us-east-1` (US East - N. Virginia)
- **Tags chuẩn:** `Project=AquacultureMonitoring`, `Owner=Aquaculture Water Quality Monitoring`
- **IAM Role:** `LabRole` (AWS Academy Learner Lab)
- **Network / VPC:** Default VPC (`us-east-1`) cho các tài nguyên AWS quản lý; các dịch vụ serverless (IoT Core, Lambda, DynamoDB, S3, SNS) giao tiếp nội bộ qua AWS backbone với IAM `LabRole`.

## Sơ đồ luồng dữ liệu (Mermaid)

```mermaid
flowchart LR
    subgraph Edge["Thiết bị mô phỏng (Wokwi)"]
        ESP["ESP32 (wifi-scan.ino)<br/>5 ao: pond-01 .. pond-05<br/>pH, DO, Water Temp"]
    end

    subgraph AWS["AWS Cloud (us-east-1 | Account 7677-8000-8959)"]
        IoT["AWS IoT Core<br/>Thing: esp32-aquaculture-sim<br/>Policy: AquacultureIoTPolicy"]
        Rule["IoT Rule<br/>AquacultureTelemetryRule<br/>SELECT * FROM 'aquaculture/ponds/+'"]
        Lambda["AWS Lambda<br/>AquacultureTelemetryProcessor<br/>IAM: LabRole<br/>So ngưỡng: pH 6.5-8.5, DO>=4.0, Temp<=32°C"]
        DDB[("Amazon DynamoDB<br/>PondTelemetry<br/>PK: pond_id, SK: timestamp")]
        S3[("Amazon S3<br/>aquaculture-data-24110028<br/>raw-data/ & athena-results/")]
        SNS["Amazon SNS<br/>AquacultureAlerts<br/>Standard Topic"]
    end

    Email["Email Notification<br/>24110028@student.hcmute.edu.vn"]

    ESP -- "MQTT/TLS (Port 8883)<br/>X.509 Certs" --> IoT
    IoT --> Rule
    Rule --> Lambda
    Lambda -- "PutItem (Dữ liệu nóng)" --> DDB
    Lambda -- "PutObject JSON (Lưu trữ thô)" --> S3
    Lambda -- "Publish nếu vượt ngưỡng" --> SNS
    SNS --> Email
```
