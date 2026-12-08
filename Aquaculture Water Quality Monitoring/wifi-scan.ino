#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <ArduinoJson.h>
#include <OneWire.h>
#include <DallasTemperature.h>

#define PIN_TEMP  4
#define PIN_PH    34
#define PIN_DO    35
#define PIN_LED   2
#define PIN_RELAY 5
#define PIN_SDA   21
#define PIN_SCL   22

#define SERIAL_INTERVAL_MS 10000UL

OneWire oneWire(PIN_TEMP);
DallasTemperature sensors(&oneWire);
LiquidCrystal_I2C lcd(0x27, 20, 4);

unsigned long lastSerialMs = 0;

String twoDigits(unsigned long n) {
  if (n < 10) {
    return "0" + String(n);
  }
  return String(n);
}

String getSimulatedTimestamp() {
  unsigned long totalSec = millis() / 1000;
  unsigned long totalMin = totalSec / 60;
  unsigned long totalHrs = totalMin / 60;
  unsigned long days = totalHrs / 24;

  unsigned long secs = totalSec - (totalMin * 60);
  unsigned long mins = totalMin - (totalHrs * 60);
  unsigned long hrs  = totalHrs - (days * 24);

  return "2026-01-01T" + twoDigits(hrs) + ":" + twoDigits(mins) + ":" + twoDigits(secs) + "Z";
}

void printLcdLine(uint8_t row, String text) {
  while (text.length() < 20) {
    text += " ";
  }
  if (text.length() > 20) {
    text = text.substring(0, 20);
  }
  lcd.setCursor(0, row);
  lcd.print(text);
}

void updateDisplay(float tempC, float phVal, float doVal, bool localAlert, bool aeratorOn) {
  String tempStatus;
  if (tempC == DEVICE_DISCONNECTED_C) {
    tempStatus = "LOI";
  } else if (tempC > 32.0) {
    tempStatus = "CAO";
  } else {
    tempStatus = "OK";
  }

  String phStatus;
  if (phVal < 6.5) {
    phStatus = "THAP";
  } else if (phVal > 8.5) {
    phStatus = "CAO";
  } else {
    phStatus = "OK";
  }

  String doStatus;
  if (doVal < 4.0) {
    doStatus = "THAP";
  } else {
    doStatus = "OK";
  }

  String ketQua;
  if (localAlert) {
    ketQua = "CANH BAO";
  } else {
    ketQua = "TOT     ";
  }

  String sucKhi;
  if (aeratorOn) {
    sucKhi = "ON";
  } else {
    sucKhi = "OFF";
  }

  String row0;
  if (tempC == DEVICE_DISCONNECTED_C) {
    row0 = "Temp: --.- C   LOI";
  } else {
    row0 = "Temp: " + String(tempC, 1) + " C   " + tempStatus;
  }

  String row1 = "pH  : " + String(phVal, 2) + "     " + phStatus;
  String row2 = "DO  : " + String(doVal, 2) + " mg/L " + doStatus;
  String row3 = "KQ:" + ketQua + " SK:" + sucKhi;

  printLcdLine(0, row0);
  printLcdLine(1, row1);
  printLcdLine(2, row2);
  printLcdLine(3, row3);
}

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_SDA, PIN_SCL);
  sensors.begin();
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_RELAY, OUTPUT);

  lcd.init();
  lcd.backlight();
  printLcdLine(0, "GIAM SAT NUOC AO #1");
  printLcdLine(1, "Dang khoi dong...");
  printLcdLine(2, "");
  printLcdLine(3, "");

  Serial.println("Khoi dong he thong giam sat chat luong nuoc (Arduino)...");
  delay(800);
}

void loop() {
  sensors.requestTemperatures();
  float baseTemp = sensors.getTempCByIndex(0);
  float basePh   = (analogRead(PIN_PH) / 4095.0) * 14.0;
  float baseDo   = (analogRead(PIN_DO) / 4095.0) * 12.0;

  bool tempAlert = false;
  if (baseTemp == DEVICE_DISCONNECTED_C || baseTemp > 32.0) {
    tempAlert = true;
  }

  bool localAlert = false;
  if (basePh < 6.5 || basePh > 8.5 || baseDo < 4.0 || tempAlert) {
    localAlert = true;
  }

  bool aeratorOn = false;
  if (baseDo < 4.0) {
    aeratorOn = true;
  }

  if (localAlert) {
    digitalWrite(PIN_LED, HIGH);
  } else {
    digitalWrite(PIN_LED, LOW);
  }

  if (aeratorOn) {
    digitalWrite(PIN_RELAY, HIGH);
  } else {
    digitalWrite(PIN_RELAY, LOW);
  }

  updateDisplay(baseTemp, basePh, baseDo, localAlert, aeratorOn);

  unsigned long now = millis();
  if (lastSerialMs == 0 || (now - lastSerialMs >= SERIAL_INTERVAL_MS)) {
    lastSerialMs = now;

    String alertText;
    if (localAlert) {
      alertText = "ON";
    } else {
      alertText = "OFF";
    }

    String aeratorText;
    if (aeratorOn) {
      aeratorText = "ON";
    } else {
      aeratorText = "OFF";
    }

    Serial.print("[pond-01] Temp=");
    Serial.print(baseTemp, 2);
    Serial.print(" C | pH=");
    Serial.print(basePh, 2);
    Serial.print(" | DO=");
    Serial.print(baseDo, 2);
    Serial.print(" mg/L | AlertLED=");
    Serial.print(alertText);
    Serial.print(" | Aerator=");
    Serial.println(aeratorText);

    String ts = getSimulatedTimestamp();
    for (int i = 1; i <= 5; i++) {
      String pondId = "pond-0" + String(i);

      float offset;
      if (i == 1) {
        offset = 0.0;
      } else {
        offset = random(-10, 11) / 25.0;
      }

      float phVal  = round(constrain(basePh + offset * 0.3, 0.0, 14.0) * 100) / 100.0;
      float doVal  = round(max(0.0f, baseDo + offset) * 100) / 100.0;
      float tmpVal = round((baseTemp + offset) * 100) / 100.0;

      JsonDocument doc;
      doc["pond_id"] = pondId;
      doc["timestamp"] = ts;
      doc["ph"] = phVal;
      doc["dissolved_oxygen_mg_l"] = doVal;
      doc["water_temp_c"] = tmpVal;

      String jsonOut;
      serializeJson(doc, jsonOut);

      Serial.print("[");
      Serial.print(pondId);
      Serial.print("] ");
      Serial.println(jsonOut);
    }

    Serial.println("  ");
  }

  delay(500);
}
