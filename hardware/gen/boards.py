"""
Board definitions: node (x7, identical), charging/upload dock, USB receiver dongle.
Run: python boards.py  (writes schematics + netlist json into ../node ../dock ../dongle)
"""
import os
from kigen import Board, Part, custom_symbol

HW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------------------
# custom symbols (pin numbers from the cited datasheets)
# ---------------------------------------------------------------------------------------
BNO085 = custom_symbol("BNO085",
    left=[("3", "VDD", "power_in"), ("28", "VDDIO", "power_in"), ("9", "CAP", "passive"), None,
          ("11", "NRST", "input"), ("4", "BOOTN", "input"), ("5", "PS1", "input"), ("6", "PS0/WAKE", "input"),
          ("10", "CLKSEL0", "input"), None, ("27", "XIN32", "input"), ("26", "XOUT32/CLKSEL1", "output"),
          None, ("2", "GND", "power_in"), ("25", "GND", "power_in")],
    right=[("18", "H_CSN", "input"), ("19", "H_SCL/SCK", "input"), ("17", "SA0/H_MOSI", "input"),
           ("20", "H_SDA/H_MISO", "output"), ("14", "H_INTN", "output"), None,
           ("15", "ENV_SCL", "bidirectional"), ("16", "ENV_SDA", "bidirectional"), None,
           ("1", "RESV_NC", "no_connect"), ("7", "RESV_NC", "no_connect"), ("8", "RESV_NC", "no_connect"),
           ("12", "RESV_NC", "no_connect"), ("13", "RESV_NC", "no_connect"), ("21", "RESV_NC", "no_connect"),
           ("22", "RESV_NC", "no_connect"), ("23", "RESV_NC", "no_connect"), ("24", "RESV_NC", "no_connect")],
    width=30.48)   # CEVA BNO08X datasheet 1000-3927 v1.17 Fig 1-6

W25Q = custom_symbol("W25Q512JV_WSON8",
    left=[("8", "VCC", "power_in"), ("3", "~{WP}/IO2", "input"), ("7", "~{HOLD}/~{RESET}/IO3", "input"), None,
          ("4", "GND", "power_in"), ("9", "EP", "passive")],
    right=[("1", "~{CS}", "input"), ("6", "CLK", "input"), ("5", "DI/IO0", "bidirectional"), ("2", "DO/IO1", "bidirectional")],
    width=25.4)   # Winbond W25Q512JV DS, 8-pad WSON 8x6 pinout

BQ25180 = custom_symbol("BQ25180",
    left=[("A2", "IN", "power_in"), None, ("B1", "SCL", "input"), ("C1", "SDA", "bidirectional"),
          ("A1", "~{INT}", "open_collector"), ("D1", "TS/MR", "input")],
    right=[("B2", "SYS", "power_out"), ("C2", "BAT", "passive"), None, None, None, ("D2", "GND", "power_in")],
    width=17.78)  # TI SLUSE99C Table 6-1

TPS62840 = custom_symbol("TPS62840DLC",
    left=[("2", "VIN", "power_in"), ("4", "EN", "input"), ("6", "STOP", "input"), ("3", "MODE", "input"),
          ("5", "VSET", "passive")],
    right=[("7", "SW", "power_out"), ("8", "VOS", "input"), None, None, ("1", "GND", "power_in")],
    width=15.24)  # TI SLVSEC6D pin functions (DLC SON-8)

CONTACTS = custom_symbol("NodeContacts4", ref="J",
    left=[("1", "VIN", "passive"), ("2", "D-", "passive"), ("3", "D+", "passive"), ("4", "GND", "passive")], width=12.7)
CELL = custom_symbol("LiPoCell", ref="BT",
    left=[("1", "+", "passive"), ("2", "-", "passive")], width=10.16)
TC2030 = custom_symbol("TC2030_SWD", ref="J",
    left=[("1", "VTREF", "passive"), ("2", "SWDIO", "passive"), ("3", "~{RESET}", "passive"),
          ("4", "SWCLK", "passive"), ("5", "GND", "passive"), ("6", "SWO", "passive")], width=12.7)

# ---------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------
FP_R = "Resistor_SMD:R_0402_1005Metric"
FP_C = "Capacitor_SMD:C_0402_1005Metric"
FP_C6 = "Capacitor_SMD:C_0603_1608Metric"
FP_L = "Inductor_SMD:L_0402_1005Metric"

def R(b, ref, val, n1, n2, sheet, mpn=None, cost=0.002, near=None, fp=FP_R):
    return b.add(Part(ref, "Device:R", val, fp, {"1": n1, "2": n2}, sheet,
                      mpn or "RC0402FR-07%sL" % val.replace(".", "R").upper(), "Yageo", cost, "Resistor 0402 1%", place=near))

def C(b, ref, val, n1, n2, sheet, mpn, cost=0.004, near=None, fp=FP_C, mfr="Murata", dnp=False, desc="Capacitor"):
    return b.add(Part(ref, "Device:C", val, fp, {"1": n1, "2": n2}, sheet, mpn, mfr, cost, desc, place=near, dnp=dnp))

def L(b, ref, val, n1, n2, sheet, mpn, cost=0.02, near=None, fp=FP_L, mfr="Murata", dnp=False, desc="Inductor"):
    return b.add(Part(ref, "Device:L", val, fp, {"1": n1, "2": n2}, sheet, mpn, mfr, cost, desc, place=near, dnp=dnp))

def TP(b, ref, net, sheet, near=None):
    return b.add(Part(ref, "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.0mm", {"1": net}, sheet,
                      "", "", 0.0, "Bare-copper test pad (bed-of-nails)", place=near or {"side": "B"}))

def FLAG(b, ref, net, sheet):
    return b.add(Part(ref, "power:PWR_FLAG", "PWR_FLAG", "", {"1": net}, sheet, "", "", 0.0, "ERC power flag",
                      place={"virtual": True}))

C100N = ("100n", "GRM155R71C104KA88D", 0.003)
C1U = ("1u", "GRM155R61A105KE15D", 0.004)
C4U7 = ("4.7u", "GRM155R60J475ME47D", 0.008)
C10U = ("10u", "GRM188R61A106KE69D", 0.012)

def cap(b, ref, spec, n1, n2, sheet, near=None, fp=None):
    v, mpn, cost = spec
    if fp is None:
        fp = FP_C6 if v == "10u" else FP_C
    return C(b, ref, v, n1, n2, sheet, mpn, cost, near=near, fp=fp)

# =======================================================================================
# NODE
# =======================================================================================
def build_node():
    b = Board("node", "IMU node", "A", os.path.join(HW, "node"),
              comments=("7 identical nodes; strap position set in firmware (UICR) - R1",
                        "4-layer 0.8 mm FR-4, JLCPCB 4L class: 0.1/0.1 mm, 0.2/0.4 mm via, ENIG",
                        "Contacts unbiased when off-dock (R17)", "Values marked TUNE set on VNA"))
    b.sheet("power", "Power, charging, dock contacts",
            "Dock contacts J1 carry VIN/D-/D+/GND. Off-dock VIN floats: BQ25180 blocks reverse current IN<-SYS, nRF USB PHY is off,\n"
            "so no pad is biased while worn (R17). U4 BQ25180 charges VBAT at 140 mA (1C) above 3.45 V, 70 mA below and during upload,\n"
            "set over I2C; TS/MR uses the 10k NTC TH1 on the cell (JEITA). U5 TPS62840 makes +3V0 (RSET 52.3k = 3.0 V).\n"
            "VBAT/2 -> AIN2 for the firmware fuel gauge. Ship mode via I2C for storage; exit by docking.")
    b.sheet("mcu", "nRF52833 MCU + 2.4 GHz radio",
            "nRF52833-QDAA in normal-voltage mode (VDD=VDDH=+3V0), REG1 DC/DC on (L1+L2). HFXO 32 MHz is the node timebase\n"
            "(TIMER1 @16 MHz, beacon ADDRESS and BNO085 H_INTN captured through PPI). LFCLK = LFRC (only used when idle).\n"
            "RF: Nordic reference matching (L3/C13) + pi-network (C14/L4/C15, TUNE) to Johanson 2450AT18B100 chip antenna.\n"
            "P0.09/P0.10 used as GPIO (UICR NFCPINS=0). SWD on Tag-Connect TC2030-NL (bottom side).")
    b.sheet("sensor", "BNO085 IMU + log flash",
            "BNO085 in SPI mode (PS1=1, PS0/WAKE=1 at reset), 32.768 kHz crystal (CLKSEL0=0), SPI mode 3 at 3 MHz.\n"
            "Only calibrated accelerometer (0x01) and calibrated gyroscope (0x02) reports enabled at 200 Hz (R5).\n"
            "W25Q512JV 64 MiB NOR on its own SPIM at 8 MHz: append-only log, 256 B CRC'd pages (power-loss safe, R9).")

    P = "power"
    # --- dock contacts + ESD
    b.add(Part("J1", CONTACTS, "DockContacts", "IMUStrap:NodeContacts_4x_P2.54", {"1": "VIN", "2": "USB_DN", "3": "USB_DP", "4": "GND"},
               P, "PCB pads, ENIG (hard-gold option)", "-", 0.0, "4 gold pads exposed through lid gasket"))
    b.add(Part("U6", "Power_Protection:USBLC6-2P6", "USBLC6-2P6", "Package_TO_SOT_SMD:SOT-666",
               {"1": "USB_DP", "6": "USB_DP", "3": "USB_DN", "4": "USB_DN", "5": "VIN", "2": "GND"}, P,
               "USBLC6-2P6", "STMicroelectronics", 0.12, "ESD protection, dock pads"))
    # --- charger
    b.add(Part("U4", BQ25180, "BQ25180", "Package_BGA:Texas_DSBGA-8_0.705x1.468mm_Layout2x4_P0.4mm",
               {"A2": "VIN", "B2": "VSYS", "C2": "VBAT", "D2": "GND", "B1": "I2C_SCL", "C1": "I2C_SDA",
                "A1": "CHG_INT_N", "D1": "CHG_TS"}, P, "BQ25180YBGR", "Texas Instruments", 0.62,
               "1-cell linear charger, power path, ship mode, I2C", single_source=True))
    cap(b, "C1", C1U, "VIN", "GND", P)
    cap(b, "C2", C10U, "VSYS", "GND", P)
    cap(b, "C3", C1U, "VBAT", "GND", P)
    b.add(Part("TH1", "Device:Thermistor_NTC", "10k B3380", "Resistor_SMD:R_0402_1005Metric", {"1": "CHG_TS", "2": "GND"}, P,
               "NCP15XH103F03RC", "Murata", 0.03, "NTC on cell face, JEITA"))
    R(b, "R1", "10k", "+3V0", "CHG_INT_N", P)
    R(b, "R2", "4.7k", "+3V0", "I2C_SCL", P)
    R(b, "R3", "4.7k", "+3V0", "I2C_SDA", P)
    # --- cell
    b.add(Part("BT1", CELL, "LP402025 140mAh", "IMUStrap:CellTabs_2x", {"1": "VBAT", "2": "GND"}, P,
               "LP402025JU+PCM+2 WIRES 50MM", "Jauch", 2.40, "LiPo 4.0x20x25 mm, 140 mAh, with PCM", place={"side": "B"}))
    # --- buck
    b.add(Part("U5", TPS62840, "TPS62840", "Package_SON:VSON-8_1.5x2mm_P0.5mm",
               {"2": "VSYS", "4": "VSYS", "6": "GND", "3": "GND", "5": "BUCK_VSET", "7": "BUCK_SW", "8": "+3V0", "1": "GND"},
               P, "TPS62840DLCR", "Texas Instruments", 0.55, "750 mA buck, 60 nA Iq, 3.0 V", single_source=True))
    R(b, "R4", "52.3k", "BUCK_VSET", "GND", P, mpn="RC0402FR-0752K3L")
    L(b, "L5", "2.2u", "BUCK_SW", "+3V0", P, "DFE201210U-2R2M=P2", 0.10, fp="Inductor_SMD:L_0805_2012Metric", desc="2.2 uH 2012 power inductor")
    cap(b, "C4", C4U7, "VSYS", "GND", P)
    cap(b, "C5", C10U, "+3V0", "GND", P)
    # --- battery sense divider
    R(b, "R5", "1M", "VBAT", "VBAT_SENSE", P)
    R(b, "R6", "1M", "VBAT_SENSE", "GND", P)
    cap(b, "C6", C100N, "VBAT_SENSE", "GND", P)
    # --- test points + flags
    for i, n in enumerate(["VIN", "VBAT", "VSYS", "+3V0", "GND", "USB_DP", "USB_DN"]):
        TP(b, "TP%d" % (i + 1), n, P)
    for i, n in enumerate(["VIN", "VBAT", "+3V0", "GND"]):
        FLAG(b, "#FLG%d" % (i + 1), n, P)

    M = "mcu"
    b.add(Part("U1", "MCU_Nordic:nRF52833_QDxx", "nRF52833-QDAA", "Package_DFN_QFN:QFN-40-1EP_5x5mm_P0.4mm_EP3.6x3.6mm", {
        "1": "DEC1", "2": "CHG_INT_N", "3": "BNO_BOOT_N", "4": "VBAT_SENSE", "5": "BNO_WAKE", "6": "LED_N",
        "7": "FL_SCK", "8": "+3V0", "9": "+3V0", "10": "VIN", "11": "DECUSB", "12": "USB_DN", "13": "USB_DP",
        "14": "FL_MOSI", "15": "FL_MISO", "16": "RESET_N", "17": "FL_CS_N", "18": "+3V0", "19": "SWDIO", "20": "SWDCLK",
        "21": "DEC5", "22": "I2C_SCL", "23": "I2C_SDA", "24": "RF_ANT", "25": "GND", "26": "DEC6", "27": "DEC3",
        "28": "XC1", "29": "XC2", "30": "+3V0", "31": "BNO_INT_N", "32": "BNO_RST_N", "33": "BNO_SCK", "34": "BNO_MOSI",
        "35": "BNO_MISO", "36": "BNO_CS_N", "37": "GND", "38": "DEC4", "39": "DCC", "40": "+3V0", "41": "GND"},
        M, "nRF52833-QDAA-R", "Nordic Semiconductor", 2.70, "BLE/2.4 GHz SoC, 512 kB flash, 128 kB RAM, USB", single_source=True))
    C(b, "C7", "100n", "DEC1", "GND", M, "GRM155R71C104KA88D", 0.003)
    C(b, "C8", "100p", "DEC3", "GND", M, "GRM1555C1H101JA01D", 0.003)
    C(b, "C9", "1u", "DEC4", "GND", M, "GRM155R61A105KE15D", 0.004)
    C(b, "C10", "820p", "DEC5", "GND", M, "GRM1555C1H821JA01D", 0.003)
    C(b, "C11", "47n", "DEC6", "GND", M, "GRM155R71C473KA01D", 0.003)
    C(b, "C12", "4.7u", "DECUSB", "GND", M, "GRM155R60J475ME47D", 0.008)
    C(b, "C16", "4.7u", "+3V0", "GND", M, "GRM155R60J475ME47D", 0.008)
    C(b, "C17", "100n", "+3V0", "GND", M, "GRM155R71C104KA88D", 0.003)
    C(b, "C18", "100n", "+3V0", "GND", M, "GRM155R71C104KA88D", 0.003)
    C(b, "C19", "1u", "VIN", "GND", M, "GRM155R61A105KE15D", 0.004)
    L(b, "L1", "10u", "DCC", "DCC_L", M, "LQM18PN100MFRL", 0.05, fp="Inductor_SMD:L_0603_1608Metric", desc="DC/DC 10 uH")
    L(b, "L2", "15n", "DCC_L", "DEC4", M, "LQG15HS15NJ02D", 0.02, desc="DC/DC 15 nH")
    b.add(Part("Y1", "Device:Crystal_GND24", "32MHz", "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm",
               {"1": "XC1", "3": "XC2", "2": "GND", "4": "GND"}, M, "XRCGB32M000F2P00R0", "Murata", 0.30,
               "32 MHz 2016, CL 8 pF, +/-10 ppm (Nordic-qualified)"))
    C(b, "C20", "12p", "XC1", "GND", M, "GRM1555C1H120JA01D", 0.003)
    C(b, "C21", "12p", "XC2", "GND", M, "GRM1555C1H120JA01D", 0.003)
    # RF: Nordic reference match + antenna pi network
    L(b, "L3", "3.9n", "RF_ANT", "RF_50", M, "LQP03TN3N9B02D", 0.03, desc="Nordic ref match, TUNE")
    C(b, "C13", "0.8p", "RF_50", "GND", M, "GJM1555C1HR80BB01D", 0.01, desc="Nordic ref match, TUNE")
    C(b, "C14", "DNP", "RF_50", "GND", M, "GJM1555C1H1R0BB01D", 0.01, dnp=True, desc="Antenna pi-match shunt 1, TUNE")
    L(b, "L4", "1.8n", "RF_50", "RF_FEED", M, "LQP03TN1N8B02D", 0.03, desc="Antenna pi-match series, TUNE")
    C(b, "C15", "DNP", "RF_FEED", "GND", M, "GJM1555C1H1R0BB01D", 0.01, dnp=True, desc="Antenna pi-match shunt 2, TUNE")
    b.add(Part("AE1", "Device:Antenna_Chip", "2450AT18B100", "RF_Antenna:Johanson_2450AT18x100",
               {"1": "RF_FEED", "2": None}, M, "2450AT18B100E", "Johanson Technology", 0.22, "2.45 GHz chip antenna 3.2x1.6 mm"))
    # LED + SWD
    b.add(Part("D1", "Device:LED", "GREEN", "LED_SMD:LED_0402_1005Metric", {"1": "LED_N", "2": "LED_A"}, M,
               "LTST-C191KGKT", "Lite-On", 0.03, "Status LED (light pipe in lid)"))
    R(b, "R7", "1k", "+3V0", "LED_A", M)
    # SWD on bottom-side bed-of-nails pads (no holes under the dense top side); +3V0/GND pads are TP4/TP5
    TP(b, "TP10", "SWDIO", M)
    TP(b, "TP11", "SWDCLK", M)
    TP(b, "TP12", "RESET_N", M)

    S = "sensor"
    b.add(Part("U2", BNO085, "BNO085", "Package_LGA:LGA-28_5.2x3.8mm_P0.5mm", {
        "3": "+3V0", "28": "+3V0", "9": "BNO_CAP", "11": "BNO_RST_N", "4": "BNO_BOOT_N", "5": "+3V0", "6": "BNO_WAKE",
        "10": "GND", "27": "BNO_XIN", "26": "BNO_XOUT", "2": "GND", "25": "GND", "18": "BNO_CS_N", "19": "BNO_SCK",
        "17": "BNO_MOSI", "20": "BNO_MISO", "14": "BNO_INT_N", "15": "BNO_ENV_SCL", "16": "BNO_ENV_SDA",
        "1": None, "7": None, "8": None, "12": None, "13": None, "21": None, "22": None, "23": None, "24": None},
        S, "BNO085", "CEVA / Bosch Sensortec", 9.80, "9-axis IMU with SH-2 hub (accel+gyro used)", single_source=True))
    C(b, "C22", "100n", "+3V0", "GND", S, "GRM155R71C104KA88D", 0.003)
    C(b, "C23", "1u", "+3V0", "GND", S, "GRM155R61A105KE15D", 0.004)
    C(b, "C24", "100n", "BNO_CAP", "GND", S, "GRM155R71C104KA88D", 0.003)
    b.add(Part("Y2", "Device:Crystal", "32.768kHz", "Crystal:Crystal_SMD_MicroCrystal_CM9V-T1A-2Pin_1.6x1.0mm",
               {"1": "BNO_XIN", "2": "BNO_XOUT"}, S, "CM9V-T1A 32.768kHz 12.5pF +/-20ppm TA QC", "Micro Crystal", 0.45,
               "BNO085 32.768 kHz crystal, CL 12.5 pF (DS 1.2.1)"))
    C(b, "C25", "18p", "BNO_XIN", "GND", S, "GRM1555C1H180JA01D", 0.003)
    C(b, "C26", "18p", "BNO_XOUT", "GND", S, "GRM1555C1H180JA01D", 0.003)
    R(b, "R8", "10k", "+3V0", "BNO_RST_N", S)
    R(b, "R9", "10k", "+3V0", "BNO_BOOT_N", S)
    R(b, "R10", "10k", "+3V0", "BNO_WAKE", S)
    R(b, "R11", "10k", "+3V0", "BNO_CS_N", S)
    R(b, "R12", "10k", "+3V0", "BNO_ENV_SCL", S)
    R(b, "R13", "10k", "+3V0", "BNO_ENV_SDA", S)
    b.add(Part("U3", W25Q, "W25Q512JV", "Package_SON:WSON-8-1EP_8x6mm_P1.27mm_EP3.4x4.3mm", {
        "8": "+3V0", "3": "+3V0", "7": "+3V0", "4": "GND", "9": "GND",
        "1": "FL_CS_N", "6": "FL_SCK", "5": "FL_MOSI", "2": "FL_MISO"}, S,
        "W25Q512JVEIQ", "Winbond", 3.30, "512 Mbit SPI NOR, 100k cycles, 20-yr retention"))
    C(b, "C27", "100n", "+3V0", "GND", S, "GRM155R71C104KA88D", 0.003)
    R(b, "R14", "10k", "+3V0", "FL_CS_N", S)
    TP(b, "TP8", "BNO_INT_N", S)
    TP(b, "TP9", "BNO_BOOT_N", S)

    # non-electrical BOM lines (costed in the node BOM)
    b.extra_bom = [
        dict(ref="PCB1", value="Node PCB 25.0x20.0 mm 4L 0.8 mm ENIG", mpn="STRAP-NODE-A", mfr="JLCPCB", cost=0.45,
             desc="EST @1k panelised", qty=1),
        dict(ref="PCBA", value="SMT assembly, 1 side, ~57 placements", mpn="-", mfr="JLCPCB", cost=1.20,
             desc="EST @1k incl. stencil/setup amortised", qty=1),
        dict(ref="-", value="Kapton + foam pad between PCB and cell", mpn="-", mfr="-", cost=0.05, desc="EST", qty=1),
        dict(ref="ENC1", value="Enclosure lid + base, PC/ABS, ultrasonic weld (mechanical/node_assembly.step)", mpn="STRAP-NODE-ENC-A",
             mfr="moulder TBD", cost=0.55, desc="EST @1k; 2-cavity family tool ~USD 9k amortised separately", qty=1),
        dict(ref="LP1", value="Light pipe / clear window, PC, 1.2 mm", mpn="-", mfr="-", cost=0.04, desc="EST", qty=1),
    ]
    # PCB description (consumed by pcbgen)
    b.pcb = dict(
        w=25.0, h=20.0, r=2.0, layers=4, thickness=0.8,
        fabclass="JLCPCB 4-layer, 0.8 mm, 0.1/0.1 mm trace/space, 0.2 mm drill / 0.4 mm via, ENIG, via-in-pad not required",
        keepouts=[(0.0, 0.0, 6.0, 9.0)],      # antenna area, x0,y0,x1,y1 (all copper layers)
        planes=[("In1.Cu", "GND"), ("In2.Cu", "+3V0")],
        outlines=[("cell", (0.0, 0.0, 25.0, 20.0), "B", "Cell LP402025 25x20x4.0 (under PCB)"),
                  ("enclosure", (-1.3, -1.3, 26.3, 21.3), "F", "Enclosure outer 27.6x22.6x8.1 mm (R3 limit 45x30x12)")],
        place={
            "AE1": (2.0, 4.0, 90, "F"),
            "U1": (10.6, 5.0, 180, "F"),
            "Y1": (10.6, 9.9, 0, "F"),
            "U2": (19.8, 5.0, 90, "F"), "Y2": (23.4, 2.2, 90, "F"),
            "U3": (20.2, 15.2, 90, "F"),
            "J1": (6.6, 18.2, 0, "F"), "U4": (6.0, 13.6, 0, "F"), "U6": (13.0, 18.4, 90, "F"),
            "U5": (12.4, 13.2, 0, "F"), "L5": (15.0, 13.2, 90, "F"), "D1": (15.2, 10.4, 0, "F"),
            "BT1": (20.0, 17.2, 0, "B"), "TH1": (14.0, 6.0, 0, "B"),
        },
        groups={  # passives auto-placed near their anchor
            "AE1": ["L4", "C14", "C15", "L3", "C13"],
            "Y1": ["C20", "C21"],
            "U1": ["C7", "C8", "C9", "C10", "C11", "C12", "L1", "L2", "C16", "C17", "C18", "C19", "R7"],
            "U2": ["C22", "C23", "C24", "C25", "C26", "R8", "R9", "R10", "R11", "R12", "R13"],
            "U3": ["C27", "R14"],
            "U4": ["C1", "C2", "C3", "R1", "R2", "R3", "R5", "R6", "C6"],
            "U5": ["C4", "C5", "R4"],
        },
        bottom_tp=True,
        root_notes="Node: nRF52833 + BNO085 + 64 MiB NOR + BQ25180 + TPS62840 + 140 mAh LiPo. Identical for all 7 strap positions (R1).")
    return b

# =======================================================================================
# DONGLE (USB receiver / sync master when host present)
# =======================================================================================
def build_dongle():
    b = Board("dongle", "USB receiver", "A", os.path.join(HW, "dongle"),
              comments=("Star hub + sync master for live sessions", "4-layer 1.0 mm, JLCPCB 4L class, via-in-pad (POFV) for aQFN73",
                        "2 chip antennas, orthogonal, SKY13351 selection diversity", ""))
    b.sheet("mcu", "nRF52840 + USB", "nRF52840 aQFN73 in high-voltage mode: VDDH = VBUS (5 V), REG0 -> VDD 3.3 V (UICR REGOUT0),\n"
            "REG1 DC/DC on. USB FS CDC to host; beacon/TDMA master; per-node antenna selection by RSSI.")
    b.sheet("rf", "RF diversity front end", "ANT -> Nordic ref match -> SKY13351-378LF SPDT -> two chip antennas at 90 deg.\n"
            "VCTL1/VCTL2 complementary from GPIO, switched in the 40 us ramp-up before each slot.")
    M, RF = "mcu", "rf"
    pins = {}
    sym = __import__("kigen").lib_symbol("MCU_Nordic", "nRF52840")
    for n, pd in sym.pins.items():
        pins[n] = None
    pins.update({
        "B1": "+3V3", "W1": "+3V3", "A22": "+3V3", "AD14": "+3V3", "AD23": "+3V3",
        "Y2": "VBUS", "AD2": "VBUS", "AB2": "DCCH", "AC5": "DECUSB", "AD4": "USB_DN", "AD6": "USB_DP",
        "B3": "DCC", "B5": "DEC4", "C1": "DEC1", "A18": "DEC2", "D23": "DEC3", "N24": "DEC5", "E24": "DEC6",
        "B7": "GND", "F23": "GND", "EP": "GND", "B24": "XC1", "A23": "XC2", "H23": "RF_ANT",
        "AC24": "SWDIO", "AA24": "SWDCLK", "AC13": "RESET_N", "AD22": "SWO",
        "AD8": "RF_VCTL1", "AD10": "RF_VCTL2", "L1": "LED1_N", "N1": "LED2_N",
    })
    b.add(Part("U1", "MCU_Nordic:nRF52840", "nRF52840-QIAA", "Package_DFN_QFN:Nordic_AQFN-73-1EP_7x7mm_P0.5mm", pins, M,
               "nRF52840-QIAA-R", "Nordic Semiconductor", 3.60, "2.4 GHz SoC with USB", single_source=True))
    caps = [("C1", "100n", "DEC1"), ("C2", "100p", "DEC2"), ("C3", "100p", "DEC3"), ("C4", "1u", "DEC4"), ("C5", "820p", "DEC5"),
            ("C6", "47n", "DEC6"), ("C7", "4.7u", "DECUSB"), ("C8", "4.7u", "+3V3"), ("C9", "100n", "+3V3"), ("C10", "100n", "+3V3"),
            ("C11", "4.7u", "VBUS"), ("C12", "100n", "+3V3")]
    mp = {"100n": "GRM155R71C104KA88D", "100p": "GRM1555C1H101JA01D", "1u": "GRM155R61A105KE15D", "820p": "GRM1555C1H821JA01D",
          "47n": "GRM155R71C473KA01D", "4.7u": "GRM155R60J475ME47D"}
    for r, v, n in caps:
        C(b, r, v, n, "GND", M, mp[v], 0.005)
    L(b, "L1", "10u", "DCC", "DCC_L", M, "LQM18PN100MFRL", 0.05, fp="Inductor_SMD:L_0603_1608Metric")
    L(b, "L2", "15n", "DCC_L", "DEC4", M, "LQG15HS15NJ02D", 0.02)
    L(b, "L3", "10u", "DCCH", "+3V3", M, "LQM18PN100MFRL", 0.05, fp="Inductor_SMD:L_0603_1608Metric", desc="REG0 DC/DC")
    b.add(Part("Y1", "Device:Crystal_GND24", "32MHz", "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm",
               {"1": "XC1", "3": "XC2", "2": "GND", "4": "GND"}, M, "XRCGB32M000F2P00R0", "Murata", 0.30, "32 MHz 10 ppm"))
    C(b, "C13", "12p", "XC1", "GND", M, "GRM1555C1H120JA01D")
    C(b, "C14", "12p", "XC2", "GND", M, "GRM1555C1H120JA01D")
    b.add(Part("J1", "Connector:USB_A", "USB-A plug", "Connector_USB:USB_A_Molex_48037-2200_Horizontal",
               {"1": "VBUS", "2": "USB_DN_C", "3": "USB_DP_C", "4": "GND", "SH": "GND"}, M, "48037-2200", "Molex", 0.55,
               "USB-A plug, SMT"))
    R(b, "R1", "22", "USB_DN_C", "USB_DN", M, mpn="RC0402FR-0722RL")
    R(b, "R2", "22", "USB_DP_C", "USB_DP", M, mpn="RC0402FR-0722RL")
    b.add(Part("U2", "Power_Protection:USBLC6-2P6", "USBLC6-2P6", "Package_TO_SOT_SMD:SOT-666",
               {"1": "USB_DP_C", "6": "USB_DP_C", "3": "USB_DN_C", "4": "USB_DN_C", "5": "VBUS", "2": "GND"}, M,
               "USBLC6-2P6", "STMicroelectronics", 0.12, "USB ESD"))
    for i, (n, col) in enumerate([("LED1_N", "GREEN"), ("LED2_N", "BLUE")]):
        b.add(Part("D%d" % (i + 1), "Device:LED", col, "LED_SMD:LED_0402_1005Metric", {"1": n, "2": "LEDA%d" % (i + 1)}, M,
                   "LTST-C191KGKT" if col == "GREEN" else "LTST-C191TBKT", "Lite-On", 0.04, "Status LED"))
        R(b, "R%d" % (3 + i), "1k", "+3V3", "LEDA%d" % (i + 1), M)
    for i, n in enumerate(["SWDIO", "SWDCLK", "RESET_N", "SWO", "+3V3", "GND", "VBUS"]):
        TP(b, "TP%d" % (i + 1), n, M)
    for i, n in enumerate(["VBUS", "+3V3", "GND"]):
        FLAG(b, "#FLG%d" % (i + 1), n, M)
    # RF
    L(b, "L4", "3.9n", "RF_ANT", "RF_50", RF, "LQP03TN3N9B02D", 0.03, desc="Nordic ref match, TUNE")
    C(b, "C15", "0.8p", "RF_50", "GND", RF, "GJM1555C1HR80BB01D", 0.01, desc="TUNE")
    C(b, "C16", "22p", "RF_50", "SW_IN", RF, "GJM1555C1H220JB01D", 0.01, desc="DC block (switch requires)")
    b.add(Part("U3", "RF_Switch:SKY13351-378LF", "SKY13351-378LF", "RF:Skyworks_SKY13351_378LF",
               {"5": "SW_IN", "1": "SW_A", "3": "SW_B", "2": "GND", "6": "RF_VCTL1", "4": "RF_VCTL2"}, RF,
               "SKY13351-378LF", "Skyworks", 0.35, "SPDT 0.1-6 GHz antenna diversity switch", single_source=True))
    for ab, sw in (("A", "SW_A"), ("B", "SW_B")):
        k = 0 if ab == "A" else 1
        C(b, "C%d" % (17 + 3 * k), "22p", sw, "ANT_%s_M" % ab, RF, "GJM1555C1H220JB01D", 0.01, desc="DC block")
        C(b, "C%d" % (18 + 3 * k), "DNP", "ANT_%s_M" % ab, "GND", RF, "GJM1555C1H1R0BB01D", 0.01, dnp=True, desc="pi shunt TUNE")
        L(b, "L%d" % (5 + k), "1.8n", "ANT_%s_M" % ab, "ANT_%s_FEED" % ab, RF, "LQP03TN1N8B02D", 0.03, desc="pi series TUNE")
        C(b, "C%d" % (19 + 3 * k), "DNP", "ANT_%s_FEED" % ab, "GND", RF, "GJM1555C1H1R0BB01D", 0.01, dnp=True, desc="pi shunt TUNE")
        b.add(Part("AE%d" % (1 + k), "Device:Antenna_Chip", "2450AT18B100", "RF_Antenna:Johanson_2450AT18x100",
                   {"1": "ANT_%s_FEED" % ab, "2": None}, RF, "2450AT18B100E", "Johanson Technology", 0.22, "chip antenna %s" % ab))
    b.extra_bom = [dict(ref="PCB1", value="Dongle PCB 16x48 mm 4L 1.0 mm ENIG POFV", mpn="STRAP-DONGLE-A", mfr="JLCPCB",
                        cost=0.90, desc="EST @1k", qty=1),
                   dict(ref="PCBA", value="SMT assembly", mpn="-", mfr="JLCPCB", cost=1.50, desc="EST", qty=1)]
    b.pcb = dict(w=48.0, h=17.0, r=1.5, layers=4, thickness=1.0,
                 fabclass="JLCPCB 4-layer, 1.0 mm, 0.1/0.1 mm, 0.2/0.4 mm via, epoxy-filled via-in-pad (aQFN73), ENIG",
                 keepouts=[(36.0, 0.0, 48.0, 17.0)], planes=[("In1.Cu", "GND"), ("In2.Cu", "+3V3")],
                 outlines=[("case", (-8.0, -1.0, 49.0, 18.0), "F", "Dongle case 57x19x8 mm incl. USB-A plug")],
                 place={"J1": (-6.4, 8.5, 180, "F"), "U2": (9.0, 8.5, 90, "F"), "U1": (19.0, 7.6, 0, "F"), "Y1": (19.0, 14.2, 0, "F"),
                        "U3": (31.0, 8.5, 0, "F"), "AE1": (43.0, 3.0, 0, "F"), "AE2": (44.5, 11.5, 90, "F"),
                        "D1": (11.5, 15.2, 0, "F"), "D2": (13.5, 15.2, 0, "F"),
                        "L4": (26.0, 8.5, 0, "F"), "C15": (26.0, 9.9, 0, "F"), "C16": (28.0, 8.5, 0, "F")},
                 groups={"U1": ["C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11", "C12", "C13", "C14",
                                "L1", "L2", "L3", "R3", "R4"],
                         "U2": ["R1", "R2"],
                         "U3": ["C17", "C18", "L5", "C19", "C20", "C21", "L6", "C22"]},
                 root_notes="Dongle: nRF52840 + SKY13351 diversity. Powered and enumerated by the host USB port.")
    return b

# =======================================================================================
# DOCK (charge 7 nodes from one USB-C + USB upload through 2 hubs)
# =======================================================================================
def build_dock():
    b = Board("dock", "7-node dock", "A", os.path.join(HW, "dock"),
              comments=("One USB-C (5 V, >=1.5 A) charges 7 nodes and uploads logs (R10, R15)",
                        "2-layer 1.6 mm FR-4, JLCPCB standard 0.15/0.15 mm, 0.3 mm drill, HASL-LF",
                        "Pogo pins Mill-Max 0906 (4 per slot) + alignment magnets", ""))
    b.sheet("input", "USB-C input, CC detect, 3.3 V",
            "USB-C sink: Rd 5.1k on CC1/CC2. U2/U3 TLV7041 compare CC1/CC2 to 0.66 V: any CC above -> source advertises >=1.5 A ->\n"
            "HIPWR_N low -> Q1 off -> EN_B high -> slots 4-7 enabled. With a default (500/900 mA) source only slots 1-3 charge and\n"
            "D2 (amber) is lit. F1 2 A PTC. U4 AP2112K-3.3 powers both hubs.")
    b.sheet("hubs", "USB 2.0 hubs (2 x USB2514B, MTT)",
            "Hub A upstream = USB-C; ports 1-3 -> slots 1-3, port 4 -> hub B. Hub B ports 1-4 -> slots 4-7.\n"
            "Straps: CFG_SEL[1:0]=00 (internal defaults), LOCAL_PWR=1 (self-powered), NON_REM=00. 24 MHz crystal each.\n"
            "Port VBUS is not switched by the hubs (slots must charge with no host attached); OCS_N reports TPS2051C faults.")
    b.sheet("slots", "7 node slots",
            "Each slot: TPS2051C 0.5 A current-limited switch -> Schottky (5.0 -> ~4.6 V, moves charger heat out of the node, R16)\n"
            "-> 4 pogo pins (VBUS, D-, D+, GND) + USBLC6 ESD. Node limits its own charge current (140 mA).")
    I, H, S = "input", "hubs", "slots"
    b.add(Part("J1", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
               {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "A4": "VBUS_C", "A9": "VBUS_C", "B4": "VBUS_C", "B9": "VBUS_C",
                "A5": "CC1", "B5": "CC2", "A6": "UP_DP_C", "B6": "UP_DP_C", "A7": "UP_DN_C", "B7": "UP_DN_C", "A8": None, "B8": None,
                "SH": "GND"}, I, "USB4105-GF-A", "GCT", 0.45, "USB-C receptacle USB2.0"))
    R(b, "R1", "5.1k", "CC1", "GND", I, mpn="RC0402FR-075K1L")
    R(b, "R2", "5.1k", "CC2", "GND", I, mpn="RC0402FR-075K1L")
    b.add(Part("F1", "Device:Polyfuse", "2A", "Fuse:Fuse_1812_4532Metric", {"1": "VBUS_C", "2": "+5V"}, I,
               "MF-MSMF200-2", "Bourns", 0.18, "PTC 2 A hold"))
    b.add(Part("U1", "Power_Protection:USBLC6-2P6", "USBLC6-2P6", "Package_TO_SOT_SMD:SOT-666",
               {"1": "UP_DP_C", "6": "UP_DP_C", "3": "UP_DN_C", "4": "UP_DN_C", "5": "VBUS_C", "2": "GND"}, I,
               "USBLC6-2P6", "STMicroelectronics", 0.12, "USB ESD"))
    R(b, "R3", "100k", "+3V3", "VREF_CC", I)
    R(b, "R4", "24.9k", "VREF_CC", "GND", I, mpn="RC0402FR-0724K9L")
    C(b, "C1", "100n", "VREF_CC", "GND", I, "GRM155R71C104KA88D")
    for k, cc in ((2, "CC1"), (3, "CC2")):
        b.add(Part("U%d" % k, "Comparator:TLV7041DBV", "TLV7041", "Package_TO_SOT_SMD:SOT-23-5",
                   {"1": "HIPWR_N", "2": "GND", "3": "VREF_CC", "4": cc, "5": "+3V3"}, I, "TLV7041DBVR", "Texas Instruments", 0.25,
                   "nano-power open-drain comparator"))
    R(b, "R5", "100k", "+3V3", "HIPWR_N", I)
    b.add(Part("Q1", "Transistor_FET:2N7002", "2N7002", "Package_TO_SOT_SMD:SOT-23", {"1": "HIPWR_N", "2": "GND", "3": "EN_B"}, I,
               "2N7002,215", "Nexperia", 0.03, "inverter"))
    R(b, "R6", "10k", "+3V3", "EN_B", I)
    b.add(Part("U4", "Regulator_Linear:AP2112K-3.3", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5",
               {"1": "+5V", "2": "GND", "3": "+5V", "4": None, "5": "+3V3"}, I, "AP2112K-3.3TRG1", "Diodes Inc", 0.12, "600 mA LDO"))
    C(b, "C2", "10u", "+5V", "GND", I, "GRM188R61A106KE69D", 0.012, fp=FP_C6)
    C(b, "C3", "10u", "+3V3", "GND", I, "GRM188R61A106KE69D", 0.012, fp=FP_C6)
    C(b, "C4", "100n", "+3V3", "GND", I, "GRM155R71C104KA88D")
    b.add(Part("D1", "Device:LED", "GREEN", "LED_SMD:LED_0603_1608Metric", {"1": "GND", "2": "PWR_LED_A"}, I,
               "LTST-C191KGKT", "Lite-On", 0.03, "Power LED"))
    R(b, "R7", "1k", "+3V3", "PWR_LED_A", I)
    b.add(Part("D2", "Device:LED", "AMBER", "LED_SMD:LED_0603_1608Metric", {"1": "EN_B", "2": "LOWPWR_LED_A"}, I,
               "LTST-C191KFKT", "Lite-On", 0.03, "Low-power-source LED"))
    R(b, "R8", "1k", "+3V3", "LOWPWR_LED_A", I)
    R(b, "R9", "10k", "+3V3", "EN_A", I)
    for i, n in enumerate(["+5V", "GND", "VBUS_C"]):
        FLAG(b, "#FLG%d" % (i + 1), n, I)

    # ---------------- hubs
    def hub(tag, ref, up_dp, up_dn, dn, ocs, rbase, cbase, yref):
        pins = {"1": dn[0][1], "2": dn[0][0], "3": dn[1][1], "4": dn[1][0], "6": dn[2][1], "7": dn[2][0], "8": dn[3][1], "9": dn[3][0],
                "5": "+3V3", "10": "+3V3", "29": "+3V3", "36": "+3V3", "15": "+3V3", "23": "+3V3", "37": "GND", "11": "GND",
                "12": None, "16": None, "18": None, "20": None,
                "13": ocs[0], "17": ocs[1], "19": ocs[2], "21": ocs[3],
                "14": "CRFILT_" + tag, "34": "PLLFILT_" + tag, "35": "RBIAS_" + tag, "32": "XO_" + tag, "33": "XI_" + tag,
                "22": "NONREM1_" + tag, "24": "CFGSEL0_" + tag, "25": "CFGSEL1_" + tag, "28": "LOCALPWR_" + tag,
                "26": "RST_N_" + tag, "27": "VBUSDET_" + tag, "30": up_dn, "31": up_dp}
        b.add(Part(ref, "Interface_USB:USB2514B_Bi", "USB2514B", "Package_DFN_QFN:QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm", pins, H,
                   "USB2514B-I/M2", "Microchip", 1.45, "4-port USB 2.0 hub, MTT", single_source=True))
        r = rbase
        R(b, "R%d" % r, "12k", "RBIAS_" + tag, "GND", H, mpn="RC0402FR-0712KL"); r += 1
        for nm in ("NONREM1_", "CFGSEL0_", "CFGSEL1_"):
            R(b, "R%d" % r, "10k", nm + tag, "GND", H); r += 1
        R(b, "R%d" % r, "10k", "+3V3", "LOCALPWR_" + tag, H); r += 1
        R(b, "R%d" % r, "10k", "+3V3", "RST_N_" + tag, H); r += 1
        R(b, "R%d" % r, "33k", "+5V", "VBUSDET_" + tag, H, mpn="RC0402FR-0733KL"); r += 1
        R(b, "R%d" % r, "68k", "VBUSDET_" + tag, "GND", H, mpn="RC0402FR-0768KL"); r += 1
        R(b, "R%d" % r, "1M", "XI_" + tag, "XO_" + tag, H); r += 1
        c = cbase
        C(b, "C%d" % c, "1u", "CRFILT_" + tag, "GND", H, "GRM155R61A105KE15D"); c += 1
        C(b, "C%d" % c, "1u", "PLLFILT_" + tag, "GND", H, "GRM155R61A105KE15D"); c += 1
        C(b, "C%d" % c, "1u", "RST_N_" + tag, "GND", H, "GRM155R61A105KE15D"); c += 1
        C(b, "C%d" % c, "18p", "XI_" + tag, "GND", H, "GRM1555C1H180JA01D"); c += 1
        C(b, "C%d" % c, "18p", "XO_" + tag, "GND", H, "GRM1555C1H180JA01D"); c += 1
        for _ in range(6):
            C(b, "C%d" % c, "100n", "+3V3", "GND", H, "GRM155R71C104KA88D"); c += 1
        C(b, "C%d" % c, "4.7u", "+3V3", "GND", H, "GRM155R60J475ME47D", 0.008); c += 1
        b.add(Part(yref, "Device:Crystal_GND24", "24MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
                   {"1": "XI_" + tag, "3": "XO_" + tag, "2": "GND", "4": "GND"}, H, "ABM8-24.000MHZ-B2-T", "Abracon", 0.25,
                   "24 MHz, CL 18 pF"))
        return r, c
    slot_dp = ["S%d_DP" % i for i in range(1, 8)]
    slot_dn = ["S%d_DN" % i for i in range(1, 8)]
    flt = ["S%d_FLT_N" % i for i in range(1, 8)]
    r, c = hub("A", "U5", "UP_DP_C", "UP_DN_C",
               [(slot_dp[0], slot_dn[0]), (slot_dp[1], slot_dn[1]), (slot_dp[2], slot_dn[2]), ("HB_DP", "HB_DN")],
               [flt[0], flt[1], flt[2], "OCS4_A"], 20, 20, "Y1")
    R(b, "R%d" % r, "10k", "+3V3", "OCS4_A", H); r += 1
    r, c = hub("B", "U6", "HB_DP", "HB_DN",
               [(slot_dp[3], slot_dn[3]), (slot_dp[4], slot_dn[4]), (slot_dp[5], slot_dn[5]), (slot_dp[6], slot_dn[6])],
               flt[3:7], r, c, "Y2")
    # ---------------- slots
    for i in range(1, 8):
        en = "EN_A" if i <= 3 else "EN_B"
        b.add(Part("U%d" % (10 + i), "Power_Management:TPS2051CDBV", "TPS2051C", "Package_TO_SOT_SMD:SOT-23-5",
                   {"5": "+5V", "1": "S%d_5V" % i, "2": "GND", "3": flt[i - 1], "4": en}, S, "TPS2051CDBVR", "Texas Instruments",
                   0.28, "0.5 A current-limited load switch"))
        R(b, "R%d" % (60 + i), "10k", "+3V3", flt[i - 1], S)
        C(b, "C%d" % (60 + i), "100n", "+5V", "GND", S, "GRM155R71C104KA88D")
        b.add(Part("D%d" % (10 + i), "Device:D_Schottky", "PMEG2010AEJ", "Diode_SMD:D_SOD-323F",
                   {"2": "S%d_5V" % i, "1": "S%d_VBUS" % i}, S, "PMEG2010AEJ,115", "Nexperia", 0.06, "Schottky 20 V 1 A"))
        C(b, "C%d" % (70 + i), "4.7u", "S%d_VBUS" % i, "GND", S, "GRM155R60J475ME47D", 0.008)
        b.add(Part("J%d" % (10 + i), "Connector_Generic:Conn_01x04", "Pogo x4", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
                   {"1": "S%d_VBUS" % i, "2": slot_dn[i - 1], "3": slot_dp[i - 1], "4": "GND"}, S,
                   "0906-0-15-20-75-14-11-0 (x4)", "Mill-Max", 4 * 0.85, "4 spring pins, 2.54 mm pitch, gold"))
        b.add(Part("U%d" % (20 + i), "Power_Protection:USBLC6-2P6", "USBLC6-2P6", "Package_TO_SOT_SMD:SOT-666",
                   {"1": slot_dp[i - 1], "6": slot_dp[i - 1], "3": slot_dn[i - 1], "4": slot_dn[i - 1], "5": "S%d_VBUS" % i, "2": "GND"},
                   S, "USBLC6-2P6", "STMicroelectronics", 0.12, "slot ESD"))
    b.extra_bom = [dict(ref="PCB1", value="Dock PCB 150x70 mm 2L 1.6 mm", mpn="STRAP-DOCK-A", mfr="JLCPCB", cost=1.60, desc="EST @1k", qty=1),
                   dict(ref="PCBA", value="SMT + THT assembly", mpn="-", mfr="JLCPCB", cost=4.00, desc="EST", qty=1),
                   dict(ref="MAG", value="Alignment magnets 4x2 mm N52 (2 per slot)", mpn="-", mfr="-", cost=0.10, desc="EST", qty=14)]
    slot_xy = [(15 + 20 * k, 50.0) for k in range(7)]
    place = {"J1": (6.0, 15.0, 90, "F"), "F1": (14.0, 8.0, 0, "F"), "U1": (14.0, 20.0, 0, "F"), "U4": (24.0, 8.0, 0, "F"),
             "U2": (24.0, 22.0, 0, "F"), "U3": (31.0, 22.0, 0, "F"), "Q1": (36.0, 22.0, 0, "F"),
             "D1": (40.0, 6.0, 0, "F"), "D2": (44.0, 6.0, 0, "F"),
             "U5": (62.0, 18.0, 0, "F"), "Y1": (62.0, 8.0, 0, "F"), "U6": (102.0, 18.0, 0, "F"), "Y2": (102.0, 8.0, 0, "F")}
    groups = {"U4": ["C2", "C3", "C4", "R7", "R8", "R9"], "U2": ["R3", "R4", "C1", "R5", "R1", "R2"], "Q1": ["R6"],
              "U5": ["R%d" % k for k in range(20, 29)] + ["C%d" % k for k in range(20, 32)] + ["R29"],
              "U6": ["R%d" % k for k in range(30, 39)] + ["C%d" % k for k in range(32, 44)]}
    for i in range(1, 8):
        x, y = slot_xy[i - 1]
        place["J%d" % (10 + i)] = (x, y, 0, "F")
        place["U%d" % (10 + i)] = (x - 5.0, y - 14.0, 0, "F")
        place["D%d" % (10 + i)] = (x + 4.0, y - 14.0, 0, "F")
        place["U%d" % (20 + i)] = (x + 4.0, y - 8.0, 0, "F")
        groups["U%d" % (10 + i)] = ["R%d" % (60 + i), "C%d" % (60 + i), "C%d" % (70 + i)]
    b.pcb = dict(w=150.0, h=70.0, r=4.0, layers=2, thickness=1.6,
                 fabclass="JLCPCB 2-layer standard, 1.6 mm, 0.15/0.15 mm, 0.3 mm drill, HASL lead-free",
                 keepouts=[], planes=[("B.Cu", "GND")], plane_x0=12.0,
                 outlines=[("slots", None, "F", "7 slots on 20 mm pitch; node sits lid-down on 4 pogo pins, located by cradle + magnets")],
                 place=place, groups=groups,
                 root_notes="Dock: USB-C sink, CC-based power gating, 2x USB2514B, 7 slots with current-limited VBUS and pogo pins.")
    return b

if __name__ == "__main__":
    for f in (build_node, build_dongle, build_dock):
        b = f()
        g = b.write()
        print(b.name, len(b.parts), "parts,", len(b.nets()), "nets,", len(g), "global")
