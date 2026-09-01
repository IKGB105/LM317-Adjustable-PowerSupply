# Adjustable LM317 Power Supply

Adjustable power supply based on the LM317 (simulated as LT317A in LTspice), documented as an honest engineering logbook: every result is marked as calculated, simulated, or pending — no invented placeholders.

- **Input:** 12 V DC
- **Real adjustable output:** **1.25 V to ≈ 9.06 V**

> ⚠️ **Not a 0–9V range.** The LM317 cannot go below ~1.25V due to its internal reference voltage (V_ref). This is a physical limitation of the component, documented in Section 3 of the report — not a design flaw.

<table>
<tr>
<td><img src="simulation/figures/ltspice_schematic.png" width="280" alt="LTspice schematic"><br><sub>LTspice — schematic</sub></td>
<td><img src="docs/figures/pcb_3d.png" width="280" alt="KiCad PCB 3D render"><br><sub>KiCad — PCB 3D render</sub></td>
<td><img src="fem/figures/warmup_mid.png" width="280" alt="COMSOL thermal simulation result"><br><sub>COMSOL — thermal result</sub></td>
</tr>
</table>

## Thermal viability (resolved)

Design target: I_max = 500 mA (a bench power supply, not derived from a specific external application).

- Worst case: minimum V_out → ΔV ≈ 10.74 V → P_d ≈ 5.37 W.
- θ_JA of the TO-220 **without a heatsink** ranges 37.9–80 °C/W depending on the manufacturer → only ~87–246 mA allowable in the worst case, well below the 500 mA target.
- **Resolution adopted:** a commercial clip-on heatsink was added to the PCB design — first a Stonecold HS-132 (θ_SA ≈ 11–13 °C/W), then upgraded to an **AAVID 531202B00000G** (θ_SA = 7.5 °C/W) once the COMSOL FEM showed the first choice insufficient.
- **COMSOL FEM confirms heating persists even with the heatsink, but closing in on viable:** stationary result for the current design (AAVID 531202B00000G heatsink + the LM317's tab modeled as real copper, not epoxy) **T_J ≈ 416.92 K ≈ 143.77 °C** at the worst-case 5.37W — down ~57°C from the previous best estimate (200.87°C with the old Stonecold heatsink and an all-epoxy chip model). The copper tab turned out to be the dominant previously-unmodeled effect (a TO-220's copper leadframe conducts ~500x better than the epoxy overmold). The analytical-vs-FEM gap narrowed from ~79°C to ~22°C. Still exceeds the LM317's 125°C max, but now by only ~19°C. This needs resolving before physical construction, not just the original 500mA question.

## Repository structure

```
docs/         LaTeX document (fuente_lm317.tex) + LM317 datasheet + figures
simulation/   LTspice project: schematic (.asc), results (.raw), and log
pcb/          KiCad project (ADJUSTABLE_PS_LM317) — schematic + PCB, ERC/DRC clean
fem/          COMSOL thermal FEM model + exported STEP geometry + figures
```

## Document

The full report (theoretical foundation, T-topology derivation, V_out equation verified against SPICE, thermal analysis, KiCad PCB design, COMSOL FEM validation, limitations) is in [`docs/fuente_lm317.pdf`](docs/fuente_lm317.pdf) — compiled and committed, no LaTeX install needed to read it.

Source is [`docs/fuente_lm317.tex`](docs/fuente_lm317.tex), if you want to edit or recompile it yourself (`pdflatex`/`latexmk`, or [Overleaf](https://www.overleaf.com/)).

## Simulation (LTspice)

Open [`simulation/LM317_12_9.asc`](simulation/LM317_12_9.asc) in [LTspice](https://www.analog.com/en/resources/design-tools-and-calculators/ltspice-simulator.html). Uses the LT317A model (simulatable equivalent of the LM317).

Topology verified from the netlist — T-configuration resistive network (not the simple 2-resistor divider from the datasheet's typical application):

```
R1 (240Ω):        OUT — N003
R2 (Rpot·w):       ADJ — N003
R3 (Rpot·(1-w)):   N003 — GND
Cadj (10µF):       N003 — GND
```

with R_pot = 1.5kΩ.

Exact steady-state output voltages for all 21 sweep points are parsed directly from the binary `.raw` file (no external library needed) via [`simulation/parse_raw.py`](simulation/parse_raw.py), producing [`simulation/vout_sweep_export.csv`](simulation/vout_sweep_export.csv). This caught a real arithmetic error in an earlier draft of the report: the worst-case V_out (w=0.999) had been computed dropping the I_ADJ correction term, giving 1.258V instead of the correct 1.333V (SPICE-confirmed: 1.3365V) — a ~76mV error that had propagated into the power/thermal calculation. Now fixed throughout.

## PCB (KiCad)

Real hardware schematic in [`pcb/ADJUSTABLE_PS_LM317/`](pcb/ADJUSTABLE_PS_LM317/) — uses a real 3-terminal potentiometer wired as a rheostat (not the T-network above, which was a SPICE modeling artifact for a 3-terminal pot). ERC and DRC both clean (`kicad-cli sch erc` / `kicad-cli pcb drc`). Not intended for fabrication — feeds directly into the COMSOL thermal validation below.

## Thermal FEM (COMSOL)

PCB geometry exported to STEP ([`fem/ADJUSTABLE_PS_LM317.step`](fem/ADJUSTABLE_PS_LM317.step)) and imported into COMSOL (*Heat Transfer in Solids*, natural convection, heat source = P_D,max from the analytical section). Getting a working model required several rounds of debugging (documented in the LaTeX report): flattening the STEP's nested assembly structure, removing a defective component solid, creating an explicit LM317-to-heatsink identity pair, and correcting a heat source unit mismatch (twice). Material properties for the LM317 body (EMC) and generic filler parts (ABS) are literature-typical assumptions, not datasheet or measured values.

**Stationary result: T_J ≈ 416.92 K ≈ 143.77 °C** at the worst case (5.37 W), for the current design: AAVID 531202B00000G heatsink (θ_SA = 7.5 °C/W, upgraded from the Stonecold HS-132), per-face convection correlations, and — the biggest single correction — the LM317's tab modeled as real **copper** instead of the epoxy molding compound used for the rest of the package (the tab turned out to be a separate solid in the 3D model, discovered by clicking it directly in COMSOL). That last fix alone accounts for most of a ~57°C drop from the previous best estimate (200.87°C). The analytical-vs-FEM gap is now ~22°C (down from ~79°C) and the result still **exceeds** the LM317's absolute maximum rated junction temperature (125°C), but by only ~19°C now — much closer to viable. **This remains the binding safety concern for the design**, ahead of the original 500mA feasibility question.

A transient (warm-up curve) study was attempted but abandoned: it hit a solver instability from the natural convection correlation's internal Rayleigh-number switch, and even after working around that (fixed heat transfer coefficient), the resulting curve showed non-physical oscillating peaks of growing amplitude — not a valid result. Not currently planned to be revisited; see the report for the full debugging log.

### Current derating (resolves the safety margin, no hardware change)

A 10-point `Parametric Sweep` over the heat source power (1.47–5.97 W) confirmed θ_JA is essentially constant (21.6–22.1 °C/W, 2.4% spread) across the operating range — empirically validated, not assumed from one point. From that, a current-derating curve:

| V_out | I_max @ T_J=125°C (no margin) | I_max @ T_J=100°C (25°C margin) |
|---|---|---|
| 1.26V (worst case) | 425 mA | 319 mA |
| 3V | 507 mA | 380 mA |
| 5V | 652 mA | 489 mA |
| 7V | 913 mA | 685 mA |
| 8–9.06V | LM317's own ~1.5A limit dominates | >850 mA |

**The full 500 mA is thermally safe (with margin) from ~5–6V upward; below that, derate down to ~319 mA at the worst case.** This resolves the safety-margin concern as a documented usage restriction, not a hardware change (see report Section 19.5 for the full table and methodology).

Still open: the remaining ~22°C analytical-vs-FEM gap may just reflect the analytical θ_JA being a generic catalog approximation, not necessarily a modeling error — and since no hardware build is planned for this project, there's no measured-T_J leg to compare against either way.

## Ripple / PSRR (LTspice `.ac`)

Ran as a separate schematic, [`simulation/LM317_ripple_psrr.asc`](simulation/LM317_ripple_psrr.asc): `V1` gets a 1V AC component on top of its 12V DC value, and an `.ac dec 20 10 1meg` sweep computes the line-to-output transfer function directly (no need to break the LT317A's internal feedback loop — that limitation only applies to true phase-margin analysis). Swept at three representative potentiometer positions (w = 0.01, 0.51, 0.999) to directly test whether PSRR degrades as R2 grows. Parsed from the complex-valued `.raw` binary via [`simulation/parse_ripple_psrr.py`](simulation/parse_ripple_psrr.py) into [`simulation/ripple_psrr_export.csv`](simulation/ripple_psrr_export.csv).

**Result: PSRR ≈ 89 dB at 120 Hz (mains ripple), dipping to ≈ 33.5 dB at its worst frequency (~15.8 kHz) — both essentially independent of w (< 1.2 dB spread across the full range).** This resolves the previously-unquantified `Cadj`-position concern below: the worst-case PSRR dip is dominated by the LT317A's own internal loop rolloff, not by R2's value.

<img src="simulation/figures/ripple_psrr_bode.png" width="420" alt="PSRR vs frequency Bode plot">

## Load regulation (LTspice, nested `.step`)

A separate schematic, [`simulation/LM317_load_regulation.asc`](simulation/LM317_load_regulation.asc), adds a constant-current load directly at the output node (`IL1 N002 0 {Iload}`, injected as a raw SPICE directive since the node has no explicit label) and sweeps it 0→500mA at the same three representative potentiometer positions used for PSRR. Parsed via [`simulation/parse_load_regulation.py`](simulation/parse_load_regulation.py) into [`simulation/load_regulation_export.csv`](simulation/load_regulation_export.csv).

**Result: ~0.01% droop (< 1mV) from no-load to 500mA, at every sampled output voltage.** Negligible per the SPICE model — well within what's usable for a bench supply.

<img src="simulation/figures/load_regulation.png" width="560" alt="Load regulation curves">

## Documented design limitation

`Cadj` ended up connected to the intermediate node N003 in the LTspice simulation (not directly to the ADJ pin as in the datasheet's typical application), due to how the 3-terminal potentiometer was modeled for simulation purposes. **Quantified (see Ripple/PSRR above): the effect is negligible** — PSRR varies by less than 1.2 dB across the full potentiometer range. Note this does **not** apply to the real KiCad hardware design, where Cadj is directly on the ADJ net.

## License

MIT — see [LICENSE](LICENSE).
