from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from functools import wraps
import pandas as pd
import re
import random
import os
# ── Flask app ──────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "ai_component_manager_secret_2024")

# Load dataset
data = pd.read_csv("components.csv")

# Simple user store
USERS = {
    "admin":    "admin123",
    "sriram":   "sriram123",
    "engineer": "eng2024"
}

# ── Auth helpers ───────────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

# ── Routes ─────────────────────────────────────────────────────────────────────
@app.route("/", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if username in USERS and USERS[username] == password:
            session["username"] = username
            return redirect(url_for("home"))
        error = "Invalid username or password."
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def home():
    total     = len(data)
    active    = len(data[data["LIFECYCLE"] == "Active"])
    nrnd      = len(data[data["LIFECYCLE"] == "NRND"])
    eol       = len(data[data["LIFECYCLE"] == "EOL"])
    functions = data["FUNCTION"].nunique()
    return render_template(
        "index.html",
        username=session["username"],
        ai_enabled=True,
        stats=dict(total=total, active=active, nrnd=nrnd, eol=eol, functions=functions)
    )

@app.route("/browse")
@login_required
def browse():
    lifecycle_filter = request.args.get("lifecycle", "all")
    function_filter  = request.args.get("function",  "all")
    sort_by          = request.args.get("sort",       "NAME")

    filtered = data.copy()
    if lifecycle_filter != "all":
        filtered = filtered[filtered["LIFECYCLE"].str.lower() == lifecycle_filter.lower()]
    if function_filter != "all":
        filtered = filtered[filtered["FUNCTION"].str.lower() == function_filter.lower()]
    if sort_by in data.columns:
        filtered = filtered.sort_values(by=sort_by)

    functions = sorted(data["FUNCTION"].unique().tolist())
    return jsonify(components=filtered.to_dict(orient="records"),
                   functions=functions,
                   total=len(filtered))

@app.route("/stats")
@login_required
def stats():
    return jsonify(
        functions  = data["FUNCTION"].value_counts().head(8).to_dict(),
        lifecycle  = data["LIFECYCLE"].value_counts().to_dict(),
        voltages   = data["VOLTAGE"].value_counts().head(6).to_dict()
    )

# ── Local Smart Inference Engine (no API needed) ──────────────────────────────

# Component type rules: (regex pattern, function, voltage, package, lifecycle, description)
COMPONENT_RULES = [
    # Voltage regulators
    (r"78\d\d|lm78|7805|7809|7812|7815|7824",
     "Voltage Regulator", "5V-24V", "TO-220", "Active",
     "Fixed positive linear voltage regulator for stable DC output."),
    (r"79\d\d|lm79|7905|7912",
     "Voltage Regulator", "5V-24V", "TO-220", "Active",
     "Fixed negative linear voltage regulator."),
    (r"lm317|lm338|lm350",
     "Adjustable Voltage Regulator", "1.2V-37V", "TO-220", "Active",
     "Adjustable positive linear voltage regulator with wide output range."),
    (r"ams1117|lm1117|ld33|ld1117",
     "Voltage Regulator", "3.3V", "SOT-223", "Active",
     "Low dropout (LDO) voltage regulator, commonly used for 3.3V supplies."),
    (r"lm2596|xl4015|xl4016|lm2576",
     "Buck Converter", "40V", "Module", "Active",
     "Step-down (buck) switching regulator for efficient DC-DC conversion."),
    (r"boost|mt3608|xl6009|lm2577",
     "Boost Converter", "5V-32V", "Module", "Active",
     "Step-up (boost) switching regulator to increase DC voltage."),

    # Op-amps
    (r"lm358|lm324|lm741|tl07|tl08|ne5532|lm386|tda20",
     "Operational Amplifier", "5V-15V", "DIP-8", "Active",
     "General purpose operational amplifier for signal amplification and filtering."),
    (r"comparator|lm393|lm339|lm311",
     "Comparator", "5V-15V", "DIP-8", "Active",
     "Voltage comparator IC for comparing two analog input signals."),

    # Timers / PWM
    (r"ne555|lm555|icm7555|na555",
     "Timer IC", "5V-15V", "DIP-8", "Active",
     "Versatile timer IC used for oscillators, pulse generation, and delays."),
    (r"tl494|sg3525|uc3842|uc3843",
     "PWM Controller", "12V-40V", "DIP-16", "Active",
     "PWM controller IC for switch-mode power supply designs."),

    # Microcontrollers
    (r"atmega|attiny|atmel",
     "Microcontroller", "5V", "DIP-28", "Active",
     "AVR 8-bit microcontroller with built-in flash, RAM, and peripherals."),
    (r"pic16|pic18|pic32",
     "Microcontroller", "5V", "DIP-40", "NRND",
     "PIC microcontroller with integrated peripherals for embedded control."),
    (r"stm32|stm8",
     "Microcontroller", "3.3V", "SMD", "Active",
     "ARM Cortex-M microcontroller with high performance and rich peripherals."),
    (r"esp8266",
     "WiFi Module", "3.3V", "SMD", "Active",
     "Low-cost WiFi SoC with TCP/IP stack for IoT applications."),
    (r"esp32",
     "WiFi Bluetooth Module", "3.3V", "SMD", "Active",
     "Dual-core WiFi and Bluetooth SoC for advanced IoT applications."),
    (r"arduino|nodemcu",
     "Development Board", "5V", "PCB", "Active",
     "Open-source microcontroller development board for rapid prototyping."),
    (r"raspberry|pico",
     "Microcontroller Board", "3.3V-5V", "PCB", "Active",
     "Single-board computer or microcontroller for embedded and IoT projects."),

    # Transistors
    (r"bc54[78]|bc55[0-9]|2n2222|2n3904|s8050|s9013|bc33[0-9]|bc63[0-9]|bc18[0-9]|bc10[89]|2sc[0-9]",
     "NPN Transistor", "40V-60V", "TO-92", "Active",
     "General purpose NPN bipolar junction transistor for switching and amplification."),
    (r"bc55[78]|bc56[0-9]|2n3906|s8550|s9012|bc32[0-9]|bc64[0-9]|2sa[0-9]",
     "PNP Transistor", "40V-60V", "TO-92", "Active",
     "General purpose PNP bipolar junction transistor for switching and amplification."),
    (r"tip12[0-9]|tip14[0-9]|bd13[0-9]|bd14[0-9]",
     "Power Transistor", "80V-100V", "TO-220", "Active",
     "Medium/high power bipolar transistor for motor drive and power switching."),
    (r"darlington|uln200",
     "Darlington Transistor", "50V-100V", "DIP-16", "Active",
     "Darlington pair transistor array for driving high-current loads."),

    # MOSFETs
    (r"irf[0-9]|irfz|irlz|irfp",
     "N Channel MOSFET", "55V-200V", "TO-220", "Active",
     "N-channel power MOSFET for high-efficiency switching applications."),
    (r"bs170|2n700[0-9]|bss138",
     "N Channel MOSFET", "60V", "TO-92", "Active",
     "Small signal N-channel MOSFET for low-power switching."),
    (r"p-channel|irf9|irfp9",
     "P Channel MOSFET", "55V-100V", "TO-220", "Active",
     "P-channel power MOSFET for high-side switching applications."),

    # Motor drivers
    (r"l293|l298|tb6612|drv88",
     "Motor Driver", "12V-46V", "DIP-16", "Active",
     "H-bridge motor driver IC for controlling DC and stepper motors."),
    (r"a4988|drv8825|tmc2208|tmc2209",
     "Stepper Motor Driver", "35V-45V", "SMD", "Active",
     "Microstepping stepper motor driver with current control."),

    # Sensors
    (r"dht11|dht22|am2302|sht[0-9]",
     "Temperature Humidity Sensor", "3.3V-5V", "Module", "Active",
     "Digital temperature and humidity sensor with single-wire interface."),
    (r"lm35|ds18b20|tmp36|mcp9700",
     "Temperature Sensor", "3.3V-5V", "TO-92", "Active",
     "Analog or digital temperature sensor with linear output."),
    (r"bmp280|bmp180|ms5611|lps22",
     "Pressure Sensor", "3.3V", "I2C", "Active",
     "Barometric pressure and altitude sensor with I2C/SPI interface."),
    (r"mpu6050|mpu9250|icm20|lsm6",
     "Gyroscope Accelerometer", "3.3V", "Module", "Active",
     "6-axis IMU combining 3-axis gyroscope and 3-axis accelerometer."),
    (r"hc.sr04|us-100|jsn-sr04",
     "Ultrasonic Sensor", "5V", "Module", "Active",
     "Ultrasonic distance sensor using echo time measurement."),
    (r"mq[0-9]|mq-[0-9]",
     "Gas Sensor", "5V", "Module", "Active",
     "Electrochemical gas sensor for detecting various gases and smoke."),
    (r"pir|hc-sr501|am312",
     "Motion Sensor", "5V", "Module", "Active",
     "Passive infrared motion detector for presence detection."),
    (r"ldr|photoresist|bh1750|tsl2561",
     "Light Sensor", "3.3V-5V", "Module", "Active",
     "Light-dependent resistor or digital ambient light sensor."),
    (r"ina219|ina226|acs712|wcs1800",
     "Current Sensor", "3.3V-5V", "Module", "Active",
     "Current sensing IC for measuring DC or AC current flow."),

    # Display
    (r"oled|ssd1306|ssd1309",
     "OLED Display", "3.3V", "I2C", "Active",
     "Monochrome OLED display module with I2C or SPI interface."),
    (r"tft|ili9341|st7789|ili9488",
     "TFT Display", "3.3V", "SPI", "Active",
     "Color TFT LCD display with SPI interface for graphics output."),
    (r"lcd|16x2|20x4|hd44780",
     "LCD Display", "5V", "PCB", "Active",
     "Character LCD display module with parallel or I2C interface."),
    (r"max7219|max7221",
     "LED Matrix Driver", "5V", "DIP-24", "Active",
     "Serial LED display driver for 7-segment or dot matrix displays."),
    (r"7.seg|seven.seg",
     "Display", "5V", "DIP", "Active",
     "7-segment LED display for numeric output."),

    # Communication
    (r"max232|max3232|sp3232",
     "RS232 Converter", "5V", "DIP-16", "Active",
     "RS-232 level converter for serial communication with PC."),
    (r"max485|max487|sp485",
     "RS485 Converter", "5V", "DIP-8", "Active",
     "RS-485 transceiver for long-distance differential serial communication."),
    (r"nrf24|nrf24l01",
     "Wireless Transceiver", "3.3V", "SMD", "Active",
     "2.4GHz wireless transceiver module for short-range communication."),
    (r"hc.0[56]|hc-05|hc-06",
     "Bluetooth Module", "5V", "Module", "Active",
     "Classic Bluetooth serial module for wireless data communication."),
    (r"sim800|sim900|sim7600",
     "GSM Module", "4V-5V", "Module", "Active",
     "GSM/GPRS module for cellular network communication and SMS."),
    (r"lora|sx1276|sx1278|ra-02",
     "LoRa Module", "3.3V", "SMD", "Active",
     "Long-range LoRa wireless module for IoT sensor networks."),
    (r"rfid|rc522|mfrc522|pn532",
     "RFID Module", "3.3V", "SPI", "Active",
     "RFID reader/writer module for contactless card identification."),
    (r"gps|neo.6|neo.7|neo.8|ublox",
     "GPS Module", "3.3V-5V", "Module", "Active",
     "GPS receiver module for location tracking and navigation."),

    # Logic ICs
    (r"74hc|74ls|74hct|cd40",
     "Logic IC", "5V", "DIP-14", "Active",
     "Digital logic gate IC for combinational and sequential logic circuits."),
    (r"shift.reg|74hc595|74hc165",
     "Shift Register", "5V", "DIP-16", "Active",
     "Serial-to-parallel or parallel-to-serial shift register IC."),

    # Diodes
    (r"1n400[0-9]|1n540[0-9]|fr10[0-9]",
     "Rectifier Diode", "400V-1000V", "DO-41", "Active",
     "General purpose rectifier diode for AC to DC conversion."),
    (r"1n4148|1n914|bat42",
     "Switching Diode", "100V", "DO-35", "Active",
     "Fast switching diode for high-frequency signal applications."),
    (r"schottky|ss14|ss34|1n5819",
     "Schottky Diode", "20V-40V", "SMA", "Active",
     "Low forward voltage Schottky diode for fast switching and rectification."),
    (r"zener|bzt|bzx",
     "Zener Diode", "3.3V-30V", "DO-35", "Active",
     "Zener diode for voltage regulation and reference applications."),

    # Power / Misc
    (r"relay",
     "Relay", "5V-12V", "Module", "Active",
     "Electromechanical relay for switching high-voltage/current loads."),
    (r"optocoupl|pc817|4n35|tlp",
     "Optocoupler", "5V-35V", "DIP-4", "Active",
     "Optocoupler for electrical isolation between circuits."),
    (r"crystal|xtal|oscillat",
     "Crystal Oscillator", "3.3V-5V", "2-Pin", "Active",
     "Quartz crystal for generating precise clock frequencies."),
    (r"buzzer|piezo",
     "Buzzer", "5V", "Module", "Active",
     "Active or passive buzzer for generating audio tones and alerts."),
    (r"servo|sg90|mg90|mg996",
     "Servo Motor", "5V", "3-Pin", "Active",
     "RC servo motor with position control via PWM signal."),
    (r"stepper|28byj|nema",
     "Stepper Motor", "5V-12V", "5-Pin", "Active",
     "Stepper motor for precise angular position control."),
    (r"rtc|ds3231|ds1307|pcf8563",
     "Real Time Clock", "3.3V-5V", "Module", "Active",
     "Real-time clock module for timekeeping with battery backup."),
    (r"eeprom|at24|24c|25lc",
     "EEPROM", "3.3V-5V", "DIP-8", "Active",
     "Electrically erasable programmable memory for data storage."),
    (r"adc|mcp3[0-9]|ads1115|ads1015",
     "ADC Converter", "3.3V-5V", "DIP-16", "Active",
     "Analog-to-digital converter for reading analog sensor values."),
    (r"dac|mcp4725|mcp4921",
     "DAC Converter", "3.3V-5V", "I2C", "Active",
     "Digital-to-analog converter for generating analog output voltages."),
    (r"tp4056|cn3791|mcp73831",
     "Battery Charger", "5V", "Module", "Active",
     "Lithium battery charger IC with protection circuit."),
    (r"triac|bt13[0-9]|bt15[0-9]|mac97",
     "Triac", "400V-600V", "TO-220", "Active",
     "Triac for AC power control in dimmer and motor speed circuits."),
    (r"scr|thyristor|tyn|c106",
     "SCR", "400V-800V", "TO-220", "Active",
     "Silicon controlled rectifier for AC/DC power switching."),
]

def _score_against_inferred(row, matched_function, matched_voltage, matched_package):
    """
    Score a CSV row against inferred specs.
    Same scoring logic as the CSV-found search:
      Function match  → 50 pts
      Voltage match   → 30 pts
      Package match   → 20 pts
    Also awards partial credit for keyword overlap and near-voltage.
    """
    score = 0
    reasons = []

    row_func     = row["FUNCTION"].lower()
    inferred_func = matched_function.lower()
    func_keywords = [w for w in inferred_func.split() if len(w) > 3]

    # Function scoring
    if row_func == inferred_func:
        score += 50
        reasons.append(f"Same function ({row['FUNCTION']})")
    elif any(kw in row_func for kw in func_keywords):
        score += 25
        reasons.append(f"Related function ({row['FUNCTION']})")

    # Voltage scoring — exact first, then numeric proximity
    if row["VOLTAGE"] == matched_voltage:
        score += 30
        reasons.append(f"Same voltage ({row['VOLTAGE']})")
    else:
        try:
            csv_v  = float(re.findall(r"[\d.]+", row["VOLTAGE"])[0])
            inf_vs = re.findall(r"[\d.]+", matched_voltage)
            if inf_vs:
                inf_v = float(inf_vs[0])
                if abs(csv_v - inf_v) <= 2:
                    score += 15
                    reasons.append(f"Similar voltage ({row['VOLTAGE']})")
        except (IndexError, ValueError):
            pass

    # Package scoring
    if row["PACKAGE"] == matched_package:
        score += 20
        reasons.append(f"Same package ({row['PACKAGE']})")

    return score, ", ".join(reasons) if reasons else "Spec similarity match"


def infer_component(name: str) -> dict:
    """
    Infer component specs from name patterns, then find alternatives
    by scoring every CSV row against those inferred specs.
    """
    n = name.lower().strip()

    matched_function  = None
    matched_voltage   = None
    matched_package   = None
    matched_lifecycle = "Active"
    matched_desc      = ""

    for pattern, func, volt, pkg, lc, desc in COMPONENT_RULES:
        if re.search(pattern, n):
            matched_function  = func
            matched_voltage   = volt
            matched_package   = pkg
            matched_lifecycle = lc
            matched_desc      = desc
            break

    if not matched_function:
        matched_function  = "Electronic Component"
        matched_voltage   = "3.3V-5V"
        matched_package   = "SMD"
        matched_lifecycle = "Active"
        matched_desc      = f"{name} is an electronic component. Specs inferred from name pattern."

    # ── Score every CSV row against inferred specs ─────────────────────────────
    alt_list = []
    for _, row in data.iterrows():
        score, reason = _score_against_inferred(
            row, matched_function, matched_voltage, matched_package
        )
        if score >= 25:                          # minimum threshold
            alt_list.append({
                "name":      row["NAME"],
                "score":     min(score, 99),
                "lifecycle": row["LIFECYCLE"],
                "voltage":   row["VOLTAGE"],
                "package":   row["PACKAGE"],
                "reason":    reason
            })

    alt_list.sort(key=lambda x: x["score"], reverse=True)
    alt_list = alt_list[:8]

    if not alt_list:
        alt_list = _generic_alternatives(matched_function)

    return {
        "found":        True,
        "source":       "local_ai",
        "name":         name.upper(),
        "voltage":      matched_voltage,
        "function":     matched_function,
        "package":      matched_package,
        "lifecycle":    matched_lifecycle,
        "description":  matched_desc,
        "alternatives": alt_list
    }


def _generic_alternatives(function: str) -> list:
    """Hardcoded fallback — only used when CSV scores nothing above threshold."""
    generic_map = {
        "Voltage Regulator":     [("LM7805","5V","TO-220"),("LM317","1.2V-37V","TO-220"),("AMS1117","3.3V","SOT-223")],
        "Operational Amplifier": [("LM358","5V","DIP-8"),("LM324","5V","DIP-14"),("TL072","12V","DIP-8")],
        "NPN Transistor":        [("BC547","45V","TO-92"),("2N2222","40V","TO-92"),("2N3904","40V","TO-92")],
        "PNP Transistor":        [("BC557","45V","TO-92"),("2N3906","40V","TO-92")],
        "N Channel MOSFET":      [("IRF540","100V","TO-220"),("IRFZ44N","55V","TO-220"),("IRF3205","55V","TO-220")],
        "Motor Driver":          [("L298N","12V","Module"),("L293D","12V","DIP-16"),("TB6612FNG","12V","SMD")],
        "Microcontroller":       [("ATmega328P","5V","DIP-28"),("ESP32","3.3V","SMD"),("STM32F103C8T6","3.3V","SMD")],
        "Temperature Sensor":    [("LM35","5V","TO-92"),("DS18B20","5V","TO-92"),("DHT22","5V","Module")],
        "Timer IC":              [("NE555","5V","DIP-8"),("ICM7555","5V","DIP-8")],
        "Relay":                 [("Relay 5V","5V","Module"),("Relay 12V","12V","Module")],
        "Rectifier Diode":       [("1N4007","1000V","DO-41"),("FR107","1000V","DO-41")],
    }
    alts = generic_map.get(function, [])
    return [
        {"name": nm, "score": 70, "voltage": v, "package": p,
         "lifecycle": "Active", "reason": f"Common {function} alternative"}
        for nm, v, p in alts
    ]

# ── Search route ───────────────────────────────────────────────────────────────
@app.route("/search", methods=["POST"])
@login_required
def search():
    req       = request.json
    component = req.get("component", "").strip()

    if not component:
        return jsonify(found=False, error="Empty query")

    # ── 1. Try CSV first ───────────────────────────────────────────────────────
    result = data[data["NAME"].str.lower().str.contains(component.lower(), na=False)]

    if not result.empty:
        selected      = result.iloc[0]
        selected_name = selected["NAME"]
        voltage       = selected["VOLTAGE"]
        function      = selected["FUNCTION"]
        package       = selected["PACKAGE"]
        lifecycle     = selected["LIFECYCLE"]

        alternatives = data[
            ((data["FUNCTION"] == function) | (data["PACKAGE"] == package)) &
            (data["NAME"] != selected_name)
        ]

        alt_list = []
        for _, row in alternatives.iterrows():
            score = 0
            if row["FUNCTION"] == function: score += 50
            if row["VOLTAGE"]  == voltage:  score += 30
            if row["PACKAGE"]  == package:  score += 20
            if score >= 50:
                alt_list.append({
                    "name":      row["NAME"],
                    "score":     score,
                    "lifecycle": row["LIFECYCLE"],
                    "voltage":   row["VOLTAGE"],
                    "package":   row["PACKAGE"],
                    "reason":    "Matched from local database"
                })

        alt_list.sort(key=lambda x: x["score"], reverse=True)

        if not alt_list:
            alt_list.append({
                "name": "No alternatives found", "score": 0,
                "lifecycle": "-", "voltage": "-", "package": "-", "reason": ""
            })

        return jsonify(
            found=True, source="database",
            name=selected_name, voltage=voltage,
            function=function, package=package,
            lifecycle=lifecycle, description="",
            alternatives=alt_list[:10]
        )

    # ── 2. Not in CSV → local AI inference ────────────────────────────────────
    result = infer_component(component)
    return jsonify(**result)

# ── AI key status ──────────────────────────────────────────────────────────────
@app.route("/ai-status")
@login_required
def ai_status():
    return jsonify(enabled=True)

if __name__ == "__main__":
    app.run(debug=True)
