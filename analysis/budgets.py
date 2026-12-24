"""
Wireless IMU strap - engineering budgets.

Run:  python budgets.py   -> writes budgets_out.md next to this file.

Every input is listed in one place (ASSUMPTIONS) with its source. "DS" = datasheet
value with section reference, "EST" = engineering estimate to be measured on the
first prototypes (see Verification Plan in the design note).
"""
import math, random, os, json

OUT = []
def md(s=""):
    OUT.append(s)

def table(header, rows):
    md("| " + " | ".join(header) + " |")
    md("|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        md("| " + " | ".join(str(c) for c in r) + " |")
    md()

# --------------------------------------------------------------------------------------
# 0. Data format
# --------------------------------------------------------------------------------------
FS = 200.0                 # Hz, R6
N_NODES = 7
SAMPLE_PAYLOAD = 12        # 3x int16 accel + 3x int16 gyro (R5)
TS_PER_SAMPLE = 4          # uint16 accel-time offset + uint16 gyro-time offset (us, vs block base)
REC = SAMPLE_PAYLOAD + TS_PER_SAMPLE      # 16 B sample record
PAGE = 256                 # NOR page
PAGE_HDR = 16              # magic2 seq4 base_ts6 node1 flags1 crc16(2)
SAMPLES_PER_PAGE = (PAGE - PAGE_HDR) // REC   # 15
SESSION_H = 2.0            # R9
SYNC_REC_PER_S = 1         # one 32 B sync-event record per second (beacon id, local capture)
SYNC_REC = 32

samples = FS * SESSION_H * 3600
pages = math.ceil(samples / SAMPLES_PER_PAGE)
sync_bytes = SYNC_REC * SYNC_REC_PER_S * SESSION_H * 3600
log_bytes = pages * PAGE + sync_bytes
FLASH_BYTES = 64 * 2**20   # W25Q512JV, 512 Mbit
page_period_ms = SAMPLES_PER_PAGE / FS * 1000

# --------------------------------------------------------------------------------------
# 1. Power budget (live streaming, worst-case normal operation)
# --------------------------------------------------------------------------------------
V_RAIL = 3.0
V_BAT_NOM = 3.7
ETA_BUCK = 0.90            # TPS62840 efficiency at ~20 mA, 3.7->3.0 V (DS fig. "Efficiency vs IOUT", ~90-92 %)

# Radio timing: baseline mode = 2 Mbps, 2.5 ms superframe (beacon + 7 slots)
PHY = {
  "2M": dict(rate=2e6, pre=2, sens=-91.0),   # nRF52833 PS: ~-93 dBm BLE 2M typ; -91 used (conservative)
  "1M": dict(rate=1e6, pre=1, sens=-95.0),   # nRF52833 PS: -95 dBm BLE 1M typ (DS 6.x Radio RX)
}
ADDR, S0LEN, CRC = 4, 2, 3
NODE_HDR = 4               # node id, flags, seq(16)
BEACON_PAYLOAD = 28        # superframe no.4, global time 6, 7x ack seq 14, ctrl 4
T_RAMP = 40e-6             # fast ramp-up (nRF52 RADIO MODECNF0.RU=Fast)
GUARD = 30e-6

def pkt_time(phy, payload):
    p = PHY[phy]
    return (p["pre"] + ADDR + S0LEN + payload + CRC) * 8 / p["rate"]

MODES = {
  # name: (phy, superframe s, samples carried per packet)
  "A: 2 Mbps / 2.5 ms (default)": ("2M", 2.5e-3, 2),
  "B: 1 Mbps / 5 ms (robust fallback)": ("1M", 5.0e-3, 3),
}

I_BNO_VDD = 7.50 + 0.15     # DS Fig 6-17: calibrated gyro VDD rail 7.50 mA; calibrated accel VDD 0.15 mA
I_BNO_VDDIO = 4.83 + 2.42 * 200/250   # DS Fig 6-17: cal. gyro 200 Hz 4.83 mA; cal. accel 250 Hz 2.42 mA (scaled to 200 Hz)
I_TX8 = 16.1                # nRF52833 +8 dBm, DCDC, 3 V (Nordic PB v1.0: 16.1 mA) - conservative vs later PS
I_RX = 6.0                  # nRF52833 RX 1M/2M, DCDC (PB v1.0 5.96 mA; later PS 4.6 mA) - conservative
I_CPU_ACTIVE = 3.3          # 52 uA/MHz x 64 MHz (PS 'CPU running from flash, DCDC')
CPU_DUTY = 0.15             # EST: SHTP parse + packetise + log per 5 ms (~0.75 ms)
I_HFXO_TIMER = 0.45         # EST: HFXO (~0.25 mA) + TIMER @16 MHz + PPI/GPIOTE; PS 'I_X32M'
I_PERIPH = 0.20             # EST: SPIM/EasyDMA bursts, SAADC, GPIOTE
I_FLASH_PP = 20.0           # W25Q512JV ICC page program typ (DS 'DC characteristics')
T_PP = 0.7e-3               # tPP typ 0.7 ms, max 3 ms (DS 'AC characteristics')
T_SPI_PAGE = (PAGE + 4) * 8 / 8e6   # 8 MHz SPIM
I_FLASH_READ = 10.0
I_FLASH_DPD = 0.001         # deep power-down between page writes
I_ERASE_WORST = 20.0 * 0.150 / (65536 / (PAGE / (page_period_ms / 1000)))  # 64 KB erase 150 ms typ / data time to fill 64 KB (if log not pre-erased on dock)
I_LED = 0.002 * 0.001 / 2.0 * 1000   # 2 mA, 1 ms every 2 s  -> mA
I_CHG_Q = 0.003             # BQ25180 battery-only quiescent (DS IQ_BAT ~3 uA)
I_VDIV = 3.7 / 2e6 * 1000   # 1M+1M battery divider, mA

def power(mode):
    phy, sf, k = MODES[mode]
    payload = NODE_HDR + k * REC
    t_tx = T_RAMP + pkt_time(phy, payload)
    t_rx = T_RAMP + 2 * GUARD + pkt_time(phy, BEACON_PAYLOAD)
    rows = []
    def add(name, state_i, duty, src):
        rows.append((name, state_i, duty, state_i * duty, src))
    add("BNO085 VDD (sensors)", I_BNO_VDD, 1.0, "DS 1000-3927 v1.17 Fig 6-17")
    add("BNO085 VDDIO (M0+ hub, cal. gyro 200 Hz + cal. accel 200 Hz)", I_BNO_VDDIO, 1.0, "DS Fig 6-17 (accel scaled 250->200 Hz, additive = conservative)")
    add("nRF52833 radio TX +8 dBm", I_TX8, t_tx / sf, f"PB v1.0; t_on={t_tx*1e6:.0f} us per {sf*1e3:.1f} ms")
    add("nRF52833 radio RX (beacon/ack)", I_RX, t_rx / sf, f"PB v1.0; t_on={t_rx*1e6:.0f} us per {sf*1e3:.1f} ms")
    add("nRF52833 CPU (64 MHz, cache)", I_CPU_ACTIVE, CPU_DUTY, "PS 52 uA/MHz; duty EST")
    add("HFXO 32 MHz + TIMER/PPI timebase", I_HFXO_TIMER, 1.0, "EST from PS")
    add("SPIM/SAADC/GPIOTE", I_PERIPH, 1.0, "EST")
    add("W25Q512JV page program", I_FLASH_PP, T_PP / (page_period_ms / 1000), "DS tPP typ 0.7 ms @ 20 mA")
    add("W25Q512JV SPI transfer", I_FLASH_READ, T_SPI_PAGE / (page_period_ms / 1000), "8 MHz SPI")
    add("W25Q512JV block erase (only if not pre-erased)", I_ERASE_WORST, 1.0, "DS tBE2 150 ms typ; worst-case case kept in total")
    add("LED status blink", I_LED, 1.0, "2 mA, 1 ms / 2 s")
    add("Battery divider 2 MOhm", I_VDIV * V_BAT_NOM / V_RAIL, 1.0, "referred to rail")
    rail = sum(r[3] for r in rows)
    p_rail = rail * V_RAIL
    i_bat = p_rail / ETA_BUCK / V_BAT_NOM + I_CHG_Q
    return rows, rail, p_rail, i_bat, t_tx, t_rx

CELL = dict(mpn="Jauch LP402025JU+PCM+2 WIRES 50MM", cap=140.0, dims=(4.0, 20.0, 25.0), mass=3.2,
            max_chg_c=1.0)  # mass EST (0.52 Wh at ~165 Wh/kg); 1C max charge per typical Jauch LP spec - VERIFY
USABLE = 0.95   # to 3.30 V cut-off at ~16 mA (C/9) - EST from typical LiPo discharge curve
EOL = 0.80      # end-of-life capacity (300+ cycles)
COLD = 1.0      # R14 specified at 25 C

md("# IMU strap - computed budgets")
md("_Generated by analysis/budgets.py. Do not edit by hand._")
md()
md("## 1. Data format")
table(["Item", "Value"], [
    ["Sample payload (R5)", f"{SAMPLE_PAYLOAD} B (accel xyz + gyro xyz, int16, calibrated, Q-point per SH-2)"],
    ["Per-sample timestamps", f"{TS_PER_SAMPLE} B (accel and gyro offsets, uint16 us from block base)"],
    ["Sample record", f"{REC} B"],
    ["Flash page", f"{PAGE} B = {PAGE_HDR} B header (magic, seq, 48-bit base time, node, flags, CRC16) + {SAMPLES_PER_PAGE} records"],
    ["Page fill period", f"{page_period_ms:.0f} ms"],
    ["Raw data rate per node", f"{FS*SAMPLE_PAYLOAD/1000:.2f} kB/s payload, {PAGE/(page_period_ms/1000)/1000:.2f} kB/s logged"],
])

md("## 2. Power budget")
results = {}
for mode in MODES:
    rows, rail, p_rail, i_bat, t_tx, t_rx = power(mode)
    results[mode] = (rail, p_rail, i_bat)
    md(f"### Mode {mode}")
    table(["Load", "State current (mA)", "Duty", "Average (mA @3.0 V)", "Source"],
          [[r[0], f"{r[1]:.2f}", f"{r[2]*100:.2f} %", f"{r[3]:.3f}", r[4]] for r in rows])
    md(f"- Rail current **{rail:.2f} mA** at 3.0 V = {p_rail:.1f} mW; buck efficiency {ETA_BUCK*100:.0f} %")
    md(f"- Battery current at {V_BAT_NOM} V: **{i_bat:.2f} mA**")
    rt_new = CELL['cap'] * USABLE / i_bat
    rt_eol = rt_new * EOL
    md(f"- Runtime, {CELL['cap']:.0f} mAh cell: new **{rt_new:.1f} h**, end-of-life (80 %) **{rt_eol:.1f} h** vs R14 4 h -> margin {rt_eol/4-1:+.0%} at EOL")
    md()
rail_A, p_A, i_bat_A = results[list(MODES)[0]]
req_cap = 4 * i_bat_A / USABLE / EOL
md(f"Minimum rated cell capacity for R14 at end of life: 4 h x {i_bat_A:.1f} mA / {USABLE} / {EOL} = **{req_cap:.0f} mAh**. "
   f"Chosen {CELL['cap']:.0f} mAh = {CELL['cap']/req_cap-1:+.0%} margin (see O1 trade-off).")
md()

# Offline (no host): master node sends 10 Hz sync beacons, others listen at 10 Hz; no streaming
def offline_current(master):
    rows, rail, *_ = power(list(MODES)[1])
    base = rail - (I_TX8 * rows[2][2]) - (I_RX * rows[3][2])
    if master:
        radio = I_TX8 * (T_RAMP + pkt_time("1M", BEACON_PAYLOAD)) * 10
    else:
        radio = I_RX * (T_RAMP + 2 * 200e-6 + pkt_time("1M", BEACON_PAYLOAD)) * 10
    rail2 = base + radio - I_CPU_ACTIVE * CPU_DUTY + I_CPU_ACTIVE * 0.10
    return rail2 * V_RAIL / ETA_BUCK / V_BAT_NOM
md(f"Offline logging (host absent): follower node {offline_current(False):.2f} mA, sync-master node {offline_current(True):.2f} mA "
   f"-> {CELL['cap']*USABLE/offline_current(True):.1f} h runtime new (R9 needs 2 h).")
md()

# Charging (R15/R16)
ICHG = 140.0   # mA, 1C; BQ25180 ICHG code 41 (40+(41-31)*10)
V_IN_NODE = 4.60   # dock 5.0 V minus Schottky (0.4 V @ 140 mA) - moves heat into dock
t_cc_80 = 0.80 * CELL['cap'] / ICHG * 60 * 1.05   # CC phase ends ~75-80 % SOC at 1C; 5 % coulombic/IR allowance
t_cc_80 += 8.0    # allowance for CV tail between ~75 % and 80 % SOC (EST)
md("## 3. Charging and heat")
pd = lambda vb, extra=0.0: (V_IN_NODE - vb) * ICHG / 1000 + extra
P_SYS_DOCKED = (V_IN_NODE - 3.0) * 0.012 * 0.15 + 3.0 * 0.012   # nRF USB + flash upload ~12 mA on 3.0 V rail via buck
theta_dock = 1 / (10.0 * 13.3e-4)   # h=10 W/m2K (natural conv + radiation), 13.3 cm2 exposed when docked
theta_worn = 1 / (10.0 * 13.3e-4)
ICHG_LOW = 70.0
def ichg(vb, upload):
    return ICHG_LOW if (vb < 3.45 or upload) else ICHG
rows = []
for vb in (3.0, 3.4, 3.5, 3.7, 4.0):
    p1 = (V_IN_NODE - vb) * ichg(vb, False) / 1000
    p2 = (V_IN_NODE - vb) * ichg(vb, True) / 1000 + P_SYS_DOCKED
    rows.append([f"{vb:.1f}", f"{ichg(vb, False):.0f} / {ichg(vb, True):.0f}", f"{p1*1000:.0f}", f"{25+p1*theta_dock:.1f}",
                 f"{p2*1000:.0f}", f"{25+p2*theta_dock:.1f}"])
table(["VBAT (V)", "ICHG mA (charge only / with upload)", "Node dissipation, charge only (mW)", "Surface (C)",
       "Node dissipation, charge + USB upload (mW)", "Surface (C)"], rows)
worst_surface = max(25 + ((V_IN_NODE - vb) * ichg(vb, u) / 1000 + (P_SYS_DOCKED if u else 0)) * theta_dock
                    for vb in [3.0 + i * 0.01 for i in range(121)] for u in (False, True))
t_cc_80 += 3.0    # ~6 % SOC (3.0-3.45 V) at half rate
md(f"- Charge current {ICHG:.0f} mA (1C) above 3.45 V, {ICHG_LOW:.0f} mA below 3.45 V and during USB upload (node firmware sets BQ25180 ICHG over I2C from its SAADC VBAT reading).")
md(f"- Time 0->80 % = **{t_cc_80:.0f} min** vs R15 90 min (margin {90/t_cc_80-1:+.0%}).")
md(f"- Worst-case docked surface temperature over the whole charge = **{worst_surface:.1f} C** at 25 C ambient vs R16 41 C (margin {41-worst_surface:.1f} K).")
md(f"- Thermal resistance node-to-air when docked: {theta_dock:.0f} K/W (h = 10 W/m2K, 13.3 cm2 exposed; EST, measure per VP-R16). "
   f"The dock feeds each slot through a Schottky (5.0 -> {V_IN_NODE} V) so ~{0.4*ICHG:.0f} mW per slot is dissipated in the dock, not in the node. "
   f"Backstop: BQ25180 TREG and nRF TEMP > 38 C -> ICHG {ICHG_LOW:.0f} mA.")
p_worn = p_A / ETA_BUCK / 1000
md(f"- Worn: node dissipation {p_worn*1000:.0f} mW -> surface <= skin 34 C + {p_worn*theta_worn:.1f} K = **{34+p_worn*theta_worn:.1f} C** (R16 41 C).")
dock_in_A = N_NODES * ICHG / 1000 * V_IN_NODE / V_IN_NODE + 0.15  # charge current drawn from 5 V + hubs/LDO ~150 mA
md(f"- Dock input: 7 x {ICHG:.0f} mA + 150 mA (2 hubs + LDO) = **{N_NODES*ICHG/1000+0.15:.2f} A at 5 V** -> needs a USB-C source advertising 1.5 A or 3 A (CC detect gates slots 4-7 otherwise).")
md()

# --------------------------------------------------------------------------------------
# 4. Memory
# --------------------------------------------------------------------------------------
md("## 4. Memory sizing (R9, R10)")
write_rate = PAGE / (page_period_ms / 1000)
pp_capacity = PAGE / 3e-3   # worst-case tPP 3 ms
table(["Item", "Value"], [
    ["Samples per node in 2 h", f"{samples:,.0f}"],
    ["Pages (256 B)", f"{pages:,}"],
    ["Sync-event records", f"{sync_bytes/1e6:.2f} MB"],
    ["Log size per node, 2 h", f"**{log_bytes/1e6:.2f} MB** ({log_bytes/2**20:.2f} MiB)"],
    ["Device", "Winbond W25Q512JVEIQ, 512 Mbit (64 MiB) NOR, WSON-8 8x6 mm"],
    ["Capacity margin", f"{FLASH_BYTES/log_bytes:.2f}x ({FLASH_BYTES/log_bytes*2:.1f} h of logging)"],
    ["Write throughput needed", f"{write_rate/1000:.2f} kB/s"],
    ["Write throughput available (tPP max 3 ms)", f"{pp_capacity/1000:.0f} kB/s -> {pp_capacity/write_rate:.0f}x"],
    ["Erase strategy", "Whole log area pre-erased while docked (chip erase); in-session 64 KB block erase only as fallback (150 ms typ / 2 s max, covered by 8 KB RAM FIFO = 2.4 s of data)"],
    ["Endurance", f"100k P/E cycles; ring buffer, each block erased once per {FLASH_BYTES/log_bytes:.1f} sessions -> > 300k sessions"],
])
UP_USB_KBPS = 600.0   # EST nRF52833 USB FS CDC-ACM bulk, sustained (FS theoretical 1.2 MB/s)
t_usb = log_bytes / (UP_USB_KBPS * 1000)
radio_eff = 1.0e6 * 0.60     # 2 Mbps link, 60 % efficiency (ACK, turnaround) shared by 7 nodes via one dongle
t_radio = N_NODES * log_bytes * 8 / radio_eff
md(f"Upload path (R10): docked nodes enumerate as USB FS CDC devices through the dock's two USB2514B hubs (MTT), all 7 in parallel. "
   f"At {UP_USB_KBPS:.0f} kB/s per node (EST) a full 2 h log takes **{t_usb:.0f} s**; 7 in parallel ~{t_usb*1.15:.0f} s incl. 15 % hub/host overhead "
   f"vs 600 s (R10) -> margin {600/(t_usb*1.15):.1f}x. Radio-only upload through the single-radio dongle would take {t_radio/60:.1f} min (fails R10) - "
   f"it is kept only for backfilling short gaps (R7).")
md()

# --------------------------------------------------------------------------------------
# 5. Sync budget (R11, R12)
# --------------------------------------------------------------------------------------
md("## 5. Sync error budget (per node: stored timestamp minus true sample instant, common-mode removed)")
U = lambda a: a / math.sqrt(3)     # std of uniform +/-a
contrib = [
    # name, worst (+/- us), sigma (us), source
    ("BNO085 report delay field quantisation (100 us LSB)", 50.0, U(50.0), "DS 1.3.5.2: delay resolution 100 us"),
    ("BNO085 sample-to-sensor-interrupt variation unit-to-unit", 50.0, U(50.0), "EST (same firmware/config, common mode removed); measure VP-R11"),
    ("BNO085 32.768 kHz crystal error over delay interval (<=10 ms, 20 ppm)", 0.2, U(0.2), "CM9V-T1A +/-20 ppm"),
    ("H_INTN -> GPIOTE -> PPI -> TIMER capture (16 MHz)", 0.13, U(0.13), "nRF52 PPI deterministic, 2 clk sync"),
    ("Beacon TX instant at dongle/master (PPI-triggered TXEN)", 0.1, U(0.1), "deterministic"),
    ("Beacon RX ADDRESS-event timestamp jitter", 1.0, U(1.0), "EST, 1 us bit time at 1 Mbps"),
    ("Propagation, 0-10 m", 0.033, U(0.033), "c"),
    ("Clock model residual (offset+skew regression, 400 beacons/s)", 2.0, 0.7, "EST: 32 MHz XO 10 ppm, phase noise negligible"),
]
worst_node = sum(c[1] for c in contrib)
sig_node = math.sqrt(sum(c[2]**2 for c in contrib))
table(["Contributor", "Worst case (+/- us)", "1-sigma (us)", "Source"],
      [[c[0], f"{c[1]:.2f}", f"{c[2]:.2f}", c[3]] for c in contrib])
pair_worst = 2 * worst_node
pair_sigma = math.sqrt(2) * sig_node
pair_p99 = 2.576 * pair_sigma
md(f"- Per node: worst {worst_node:.0f} us, sigma {sig_node:.0f} us")
md(f"- **Node pair (R11): worst-case {pair_worst:.0f} us, RSS 99th percentile {pair_p99:.0f} us** vs 1000 us -> margin {1000/pair_worst:.1f}x (worst) / {1000/pair_p99:.1f}x (RSS)")
# holdover
skew_est_err = 0.2   # ppm after 10 s regression
temp_slope = 0.2     # ppm/C AT-cut 32 MHz near 30 C (EST, crystal DS f-T curve)
dT = 5.0             # C change in 60 s (worst, e.g. leaving dock / sweating)
hold = 60 * (skew_est_err + 0.5 * temp_slope * dT)
md(f"- Holdover 60 s (R12): skew error {skew_est_err} ppm + temperature drift {temp_slope} ppm/C x {dT} C ramp -> {hold:.0f} us; "
   f"pair worst {pair_worst+hold:.0f} us vs 2000 us -> margin {2000/(pair_worst+hold):.1f}x. Without skew compensation a 40 ppm "
   f"pair would drift 2.4 ms in 60 s (fails) - skew compensation is mandatory.")
md(f"- Offline sessions: sync master = lowest strap position present (default pelvis); every node logs every received beacon "
   f"(sequence, local capture) as sync-event records; host re-fits offset/skew piecewise after upload (two-sided smoothing), so offline "
   f"accuracy equals or beats live accuracy. Master handover keeps the global timebase continuous (new master is already disciplined).")
md()

# --------------------------------------------------------------------------------------
# 6. RF link budget (R13)
# --------------------------------------------------------------------------------------
md("## 6. RF link budget (2.44 GHz)")
f = 2.44e9
fspl = lambda d: 20 * math.log10(d) + 20 * math.log10(f) - 147.55
cases = [
    # name, Pt, Gt, d, body, Gr, phy
    ("Node -> dongle, 10 m, LOS, 2M", 8, -6, 10, 0, 0, "2M"),
    ("Node -> dongle, 10 m, torso shadow typ indoor (20 dB), 2M", 8, -6, 10, 20, 0, "2M"),
    ("Node -> dongle, 10 m, torso shadow worst (30 dB), 2M", 8, -6, 10, 30, 0, "2M"),
    ("Node -> dongle, 10 m, torso shadow worst (30 dB), 1M fallback", 8, -6, 10, 30, 0, "1M"),
    ("Dongle -> node beacon, 10 m, worst (30 dB), 2M", 8, 0, 10, 30, -6, "2M"),
    ("Node <-> node on body, 2 m, around torso (CM3 worst 35 dB), 1M", 8, -6, 2, 35, -6, "1M"),
]
rows = []
for name, pt, gt, d, body, gr, phy in cases:
    pr = pt + gt - fspl(d) - body + gr
    m = pr - PHY[phy]["sens"]
    rows.append([name, pt, gt, f"{fspl(d):.1f}", body, gr, f"{pr:.1f}", PHY[phy]["sens"], f"**{m:.1f}**"])
table(["Path", "Pt dBm", "Gt dBi", "FSPL dB", "Body dB", "Gr dBi", "Prx dBm", "Sens dBm", "Margin dB"], rows)
md("Antenna gains: node chip antenna (Johanson 2450AT18B100E, peak +0.5 dBi on its eval board) derated to -6 dBi for small ground "
   "plane and body proximity (EST, measure VP-R13); dongle chip antennas 0 dBi. Required fade margin: Rayleigh 10 % outage ~10 dB single branch; "
   "dongle selection diversity (2 orthogonal antennas, SKY13351 switch) + per-superframe frequency hopping decorrelate fades, so the "
   "design target is >= 10 dB margin at typical shadowing and > 0 dB at worst shadowing with 1M fallback.")
md()

# Airtime
md("## 7. Airtime and throughput (R6, R7)")
rows = []
for mode, (phy, sf, k) in MODES.items():
    payload = NODE_HDR + k * REC
    t_node = T_RAMP + pkt_time(phy, payload) + GUARD
    t_b = T_RAMP + pkt_time(phy, BEACON_PAYLOAD) + GUARD
    used = t_b + N_NODES * t_node
    offered = N_NODES * FS * REC
    capacity = N_NODES * (k * REC) / sf
    rows.append([mode, f"{payload} B", f"{t_node*1e6:.0f} us", f"{used*1e3:.2f} / {sf*1e3:.2f} ms ({used/sf:.0%})",
                 f"{offered/1000:.1f} kB/s", f"{capacity/1000:.1f} kB/s", f"{capacity/offered:.1f}x"])
table(["Mode", "Node payload", "Node slot", "Superframe used", "Offered load (7 nodes)", "Slot capacity", "Retransmission headroom"], rows)

# --------------------------------------------------------------------------------------
# 8. Latency + loss Monte Carlo (R7, R8)
# --------------------------------------------------------------------------------------
md("## 8. Latency and live loss - Monte Carlo (R7, R8)")
md("Model: sample instant -> BNO085 processing (uniform 1.0-3.7 ms; DS Fig 6-15 gives 3.7 ms for fused outputs at 200 Hz, calibrated "
   "outputs are expected lower) -> SPI read 0.2 ms -> wait for the node's slot (uniform over superframe) -> air time -> dongle USB FS "
   "(uniform 0-1 ms frame) -> host OS (lognormal, median 1 ms, p99.9 ~ 6 ms, EST). Channel: Gilbert-Elliott per packet: good state "
   "PER 2 %, bad state (deep fade/torso shadow) PER 60 %, mean bad burst 15 ms, bad 5 % of the time (EST, conservative). "
   "A sample is retransmitted in every packet until acknowledged by a later beacon, up to the 50 ms deadline; later it is counted as live loss "
   "(it is still backfilled from flash after the session).")
random.seed(1)

def sim(phy, sf, k, n=400000, p_good=0.02, p_bad=0.60, burst_ms=15.0, frac_bad=0.05):
    payload = NODE_HDR + k * REC
    t_air = T_RAMP + pkt_time(phy, payload)
    # transition probabilities per packet opportunity
    q_bg = sf * 1000 / burst_ms            # bad->good
    q_gb = q_bg * frac_bad / (1 - frac_bad)
    lat = []
    lost = 0
    state_bad = False
    for _ in range(n):
        t = random.uniform(1.0, 3.7) + 0.2
        wait = random.uniform(0, sf * 1000)
        t += wait
        delivered = False
        attempts = 0
        while t <= 50.0:
            # state evolves per packet opportunity
            if state_bad:
                if random.random() < q_bg: state_bad = False
            else:
                if random.random() < q_gb: state_bad = True
            per = p_bad if state_bad else p_good
            attempts += 1
            if random.random() > per:
                t += t_air * 1000
                delivered = True
                break
            # only k samples fit per packet; a backlog can delay re-sending by one more superframe
            t += sf * 1000
        if not delivered:
            lost += 1
            continue
        t += random.uniform(0, 1.0)                       # USB FS frame
        t += math.exp(random.gauss(math.log(1.0), 0.7))   # host OS
        if t > 50.0:
            lost += 1                                    # delivered too late counts as lost for live use
            continue
        lat.append(t)
    lat.sort()
    pct = lambda p: lat[int(p * (len(lat) - 1))]
    return dict(p50=pct(0.5), p95=pct(0.95), p999=pct(0.999), loss=lost / n)

rows = []
mc = {}
for mode, (phy, sf, k) in MODES.items():
    r = sim(phy, sf, k)
    mc[mode] = r
    loss = f"{r['loss']*100:.4f} %" if r['loss'] > 0 else "< 0.0003 % (0 of 400k)"
    rows.append([mode, f"{r['p50']:.1f}", f"**{r['p95']:.1f}** (R8 <= 20)", f"**{r['p999']:.1f}** (R8 <= 50)", f"**{loss}** (R7 <= 0.1 %)"])
# stress case: twice as hostile channel
r = sim("2M", 2.5e-3, 2, p_good=0.05, p_bad=0.8, burst_ms=30, frac_bad=0.10)
rows.append(["Stress: mode A, PER 5 %/80 %, 30 ms bursts, 10 % bad", f"{r['p50']:.1f}", f"{r['p95']:.1f}", f"{r['p999']:.1f}", f"{r['loss']*100:.4f} %"])
table(["Mode", "p50 (ms)", "p95 (ms)", "p99.9 (ms)", "Live loss after retransmission"], rows)

json.dump(dict(power={k: dict(rail_mA=v[0], rail_mW=v[1], ibat_mA=v[2]) for k, v in results.items()},
               cell=CELL, log_MB=log_bytes/1e6, upload_s=t_usb*1.15, sync_pair_worst_us=pair_worst,
               sync_pair_p99_us=pair_p99, holdover_us=pair_worst+hold, charge_min=t_cc_80,
               mc=mc), open(os.path.join(os.path.dirname(__file__), "budgets_out.json"), "w"), indent=1)
open(os.path.join(os.path.dirname(__file__), "budgets_out.md"), "w", encoding="utf8").write("\n".join(OUT))
print("\n".join(OUT))
