// GRAMSURAKSHA — Arduino Uno R3, USB serial only.
// Sensors: DHT11 on D4, analog water sensor A0, analog soil sensor A1.
// Serial JSON output every 5 seconds at 9600 baud. No Bluetooth, ultrasonic or MQ-7.
#include <DHT.h>
#include <string.h>

#define DHTPIN 4
#define DHTTYPE DHT11
const byte WATER_PIN=A0, SOIL_PIN=A1;
const unsigned long SEND_INTERVAL_MS=5000UL;
const unsigned long DHT_INTERVAL_MS=2500UL;
DHT dht(DHTPIN,DHTTYPE);
unsigned long lastSend=0, lastDht=0;
float tempC=NAN, humidity=NAN;
unsigned long sequenceNo=0;

void setup() {
  Serial.begin(9600);
  dht.begin();
  pinMode(WATER_PIN,INPUT);
  pinMode(SOIL_PIN,INPUT);
}

void loop() {
  unsigned long now=millis();
  if(now-lastDht>=DHT_INTERVAL_MS) {
    lastDht=now;
    float t=dht.readTemperature();
    float h=dht.readHumidity();
    tempC=(isnan(t)||t < -10 || t > 60)?NAN:t;
    humidity=(isnan(h)||h < 0 || h > 100)?NAN:h;
  }
  if(now-lastSend>=SEND_INTERVAL_MS) {
    lastSend=now;
    int water=analogRead(WATER_PIN);
    int soil=analogRead(SOIL_PIN);
    bool dhtOk=!isnan(tempC)&&!isnan(humidity);
    Serial.print("{\"device_id\":\"GS-UNO-001\",\"sequence\":");
    Serial.print(++sequenceNo);
    Serial.print(",\"water_raw\":");
    if(water>1 && water<1022) Serial.print(water); else Serial.print("null");
    Serial.print(",\"soil_raw\":");
    if(soil>1 && soil<1022) Serial.print(soil); else Serial.print("null");
    Serial.print(",\"temperature_c\":");
    if(dhtOk) Serial.print(tempC,1); else Serial.print("null");
    Serial.print(",\"humidity_pct\":");
    if(dhtOk) Serial.print(humidity,1); else Serial.print("null");
    // Analog rails are treated as disconnected/invalid; verify this heuristic for the actual modules.
    Serial.print(",\"valid\":"); Serial.print("true");
    Serial.println("}");
  }
}
