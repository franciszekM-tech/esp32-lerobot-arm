#include <ESP32Servo.h>

int pinBase=2, pinShoulder=4, pinElbow=5, pinWrist=18, pinGripper=19;
int j1_x=34, j1_y=35, j1_sw=32;
int j2_x=33, j2_y=36, j2_sw=23;

Servo sBase, sShoulder, sElbow, sWrist, sGripper;

float angleBase=90, angleShoulder=90, angleElbow=90, angleWrist=90;
float angleGripper=90;

int gripperClosed=90, gripperOpen=145;

int deadzone = 300;
float stepSize = 0.5;
float gripperStep = 0.5;

bool autoMode = false;           // false = joysticki, true = sterowanie z PC
unsigned long lastReport = 0;
const int reportInterval = 33;   // ok. 30 razy na sekunde

String inputBuffer = "";

int readDelta(int raw) {
  int diff = raw - 2048;
  if (abs(diff) < deadzone) return 0;
  return (diff > 0) ? 1 : -1;
}

void setup() {
  Serial.begin(115200);

  pinMode(j1_sw, INPUT_PULLUP);
  pinMode(j2_sw, INPUT_PULLUP);

  sBase.attach(pinBase);
  sShoulder.attach(pinShoulder);
  sElbow.attach(pinElbow);
  sWrist.attach(pinWrist);
  sGripper.attach(pinGripper);

  writeAll();
}

void writeAll() {
  sBase.write(angleBase);
  sShoulder.write(angleShoulder);
  sElbow.write(angleElbow);
  sWrist.write(angleWrist);
  sGripper.write(angleGripper);
}

void handleCommand(String cmd) {
  cmd.trim();

  if (cmd == "MODE:AUTO")   { autoMode = true;  return; }
  if (cmd == "MODE:MANUAL") { autoMode = false; return; }

  // format: A:90.0,90.0,90.0,90.0,90.0
  if (cmd.startsWith("A:")) {
    cmd = cmd.substring(2);
    float vals[5];
    int idx = 0;
    while (idx < 5) {
      int comma = cmd.indexOf(',');
      String part = (comma == -1) ? cmd : cmd.substring(0, comma);
      vals[idx++] = part.toFloat();
      if (comma == -1) break;
      cmd = cmd.substring(comma + 1);
    }
    if (idx == 5) {
      angleBase     = constrain(vals[0], 0, 180);
      angleShoulder = constrain(vals[1], 0, 180);
      angleElbow    = constrain(vals[2], 0, 180);
      angleWrist    = constrain(vals[3], 0, 180);
      angleGripper  = constrain(vals[4], gripperClosed, gripperOpen);
      writeAll();
    }
  }
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') { handleCommand(inputBuffer); inputBuffer = ""; }
    else if (c != '\r') { inputBuffer += c; }
  }

  if (!autoMode) {
    angleBase     -= readDelta(analogRead(j1_y)) * stepSize;
    angleShoulder += readDelta(analogRead(j1_x)) * stepSize;
    angleElbow    += readDelta(analogRead(j2_y)) * stepSize;
    angleWrist    += readDelta(analogRead(j2_x)) * stepSize;

    angleBase     = constrain(angleBase, 0, 180);
    angleShoulder = constrain(angleShoulder, 0, 180);
    angleElbow    = constrain(angleElbow, 0, 180);
    angleWrist    = constrain(angleWrist, 0, 180);

    if (digitalRead(j1_sw) == LOW)      angleGripper -= gripperStep;
    else if (digitalRead(j2_sw) == LOW) angleGripper += gripperStep;
    angleGripper = constrain(angleGripper, gripperClosed, gripperOpen);

    writeAll();
  }

  if (millis() - lastReport >= reportInterval) {
    lastReport = millis();
    Serial.print("S:");
    Serial.print(angleBase, 1);    Serial.print(",");
    Serial.print(angleShoulder, 1);Serial.print(",");
    Serial.print(angleElbow, 1);   Serial.print(",");
    Serial.print(angleWrist, 1);   Serial.print(",");
    Serial.println(angleGripper, 1);
  }

  delay(15);
}