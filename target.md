# Target: Trade Intelligence and Incentive Engine

**Owner:** Sneha Biradar
**Project:** Maritime Port Intelligence Platform (YellowSense) for New Mangalore Port Authority (NMPA)
**My module:** Trade Intelligence and Incentive Engine (teammates own Cargo Forecasting and Vessel Intelligence)
**Last updated:** 18-11-2026

---

## 1. Goal

Help NMPA's Traffic, Finance and management teams decide **when to offer a discount to a customer, and when not to**.
The Incentive Engine shows what each cargo earns, which customers and cargos are at risk and why, and what a discount
would really cost, using only NMPA's own public documents.

## 2. Final targets (what "done" means)

| # | Target | Status |
|---|---|---|
| 1 | Built only on real NMPA and Ministry of Ports data, with every figure traceable to its source | Done |
| 2 | All 334 daily vessel reports held as original PDFs; 277 checked by two independent readings | Done (to 7 Nov 2026) |
| 3 | Clean, simple interface designed for port officers; to be tried with NMPA's team | Built (five tabs); NMPA trial pending |
| 4 | Discount calculator and scenarios based on real tonnes, not guesses | Done |
| 5 | Scheme register that follows NMPA's own way of designing and approving schemes | Done |
| 6 | Data refreshed automatically with one command (can run weekly) | Done |
| 7 | All automated tests passing | Done (414 tests, with Bhaskar's) |
| 8 | Demo to NMPA's team | Pending |
| 9 | Estimates turned into checked figures with NMPA's billing data | Pending NMPA data |
| 10 | Individual logins for NMPA officers (pilot use) | Built; waiting for the pilot decision |

## 3. Starting point (10-11-2026)

Tracking with daily branches starts today. What already exists in the project on this date:

- Trade Intelligence and Incentive Engine, built on NMPA and Ministry of Ports public data
- 334 daily vessel reports (to 7 Nov 2026), all held as original PDFs; 277 checked by two independent readings
- Five-tab interface: Start here, What we earn, Customers & cargo, Plan a discount, Schemes
- Discount calculator on actual last-12-months tonnes, with "What if" scenarios from real data
- Scheme register with NMPA scheme templates, expected cost and a "ready for review" checklist
- NMPA's 5 schemes in force, read from its own trade notices
- How other major ports design schemes (design references only)
- One-command data refresh (`scripts/refresh_all.py`)
- 257 automated tests, all passing

## 4. Pending

**Waiting on NMPA (through a nodal officer):**
- Billed wharfage by cargo for the latest year (turns estimates into checked figures)
- Confirmation of customer names (e.g. two spellings of the same company)
- Current container royalty per TEU at Berth 14
- Vessel charge rate for green-cargo ships (mentioned in the Harit policy, no rate given)
- A nodal officer for data and follow-up
- Ship sizes (GRT) of the ships calling at Berths 14 and 16, to price the container and Cape-size rebates

**Waiting on publication:**
- NMPA October 2026 container and Traffic & Performance statements
- Ministry of Ports October 2026 major ports report

**My own work:**
- Add schemes of the remaining major ports (Mumbai, Chennai, Kamarajar, Visakhapatnam, Kolkata) as design references
- Update the presentation script to the new tab names
- Decide with the mentor: demo only, or pilot with individual logins

## 5. This week (10-11-2026 to 16-11-2026)

- [x] Check the new "Plan a discount" and "Schemes" tabs on screen and fix anything that looks off
- [ ] Rehearse the 10-minute demo using `DEMO_SCRIPT_NMPA.md`
- [ ] Send the data request to NMPA (list in section 4)
- [ ] Run the weekly refresh on Monday (`python scripts\refresh_all.py`)
- [ ] Add the remaining five major ports' scheme designs
- [ ] Create a new branch every day, named `feature_name_date`

## 6. Today: 18-11-2026

**Branch:** `visual_product_18-11-2026`

- [x] Product look: every Incentive Engine and Trade Intelligence section leads with a chart; analysis tables in "See the details"; worklists stay open
- [x] 21 new charts in all: scheme timeline, schemes judged, did it pay, rates vs NMPA accounts, compare designs, shared pool, readiness, claims, circulars, PPP income, ship charges, schemes ending, register, one budget, did a discount work, other ports' designs, settlement by month; Trade Intelligence data status and coverage
- [x] Stars on the real-data tabs (Vessel Intelligence, Cargo Forecasting, Trade Intelligence, Incentive Engine)
- [x] NMPA data request updated from the 17 Sep site visit report (IPOS, BMIS, VTMS pilot times)
- [x] Production visuals: KPI tiles with sparklines, treemap, waterfall, customer risk map, berth bullet charts, claims funnel, cargo-flow Sankey, major-ports map (works offline)
- [x] Share-by-month rebuilt as small multiples (complete view by default; gaps bridged, never filled); cargo-flow Sankey with a fixed layout (no crossing flows)
- [x] 416 automated tests passing (with Bhaskar's)

## Earlier: 17-11-2026

**Branch:** `board_note_17-11-2026`

- [x] Board agenda note drafts carry the engine's evidence: earlier NMPA schemes for the cargo, kept per extra tonne after handling cost, berth room, approval route (to be confirmed by NMPA)
- [x] Data request for NMPA prepared (NMPA_Data_Needs_Questions: 5 datasets + 3 questions, checked against public sources)
- [x] Compare scheme designs side by side (Plan a discount): cost, net, break-even, customer duty, risk
- [x] Customer call sheet on request (Customers & cargo): facts and suggested talking points
- [x] NMPA circulars and trade notices (Sidhesh Sir's point 5): sorted, what each affects; automatic reading only after NMPA's permission
- [x] Five NMPA notices added (container rebate 2023-2026, coastal container free storage 2019-2022); settlement list applies the rebate in force on each date
- [x] Merged Bhaskar's Vessel Intelligence and tariff calculator work (MERGE_NOTES.md)
- [x] 414 automated tests passing (325 + Bhaskar's 89)
- [ ] Next: act on what NMPA agrees to share; "pay only when ready" template once the 2023 performance-norms notice is held

## Earlier: 14-11-2026

**Branch:** `settlement_list_14-11-2026`

- [x] Monthly settlement list for Finance: qualifying container and Cape-size calls, iron ore exporters; CSV download
- [x] Uploads yesterday's shared budget pool and rebate claims, which were not yet on GitHub
- [x] Ship stays rebuilt to 7 Nov 2026 (had stopped at 14 Sep 2026) and added to the weekly refresh
- [x] Public data: NMPA berth capacity (official); public ship sizes and USD-INR rates added to the weekly refresh
- [x] Berth check now also measures against NMPA's usable capacity and names berths with room
- [x] Pitch deck: learned berth times updated (21 / 44 / 52 hours)
- [x] Public data: NMPA's published handling cost per tonne (budget document); Ministry turnaround times of all 12 major ports
- [x] Back-fill of older daily reports (direct mode, Apr-Aug 2025) ready; iron ore base uses whatever months are held
- [x] Approval route: NMPA's delegation documents as references; limits used only after NMPA confirms them
- [x] Scheme history: Cape-size rebate since Apr 2021, container rebate since 2023, 2023 performance norms; every notice row sourced
- [x] NMPA Citizen's Charter standards next to turnaround; days in each step for rebate claims
- [x] Confirm customer names: one review list for Traffic, biggest cargo first; nothing changes until an officer applies
- [x] Prepare a claim from the settlement list (pre-fills the form; the officer checks and submits)
- [x] One-page brief on request (Start here): actions, customers, schemes ending, claims, other ports, busy berths
- [x] Did each scheme pay for itself? Net benefit after cost, never firmer than the evidence
- [x] 315 automated tests passing
- [ ] Next: one-page data request letter to NMPA (billing, ship sizes, customer names, FY 2025-26 by exporter, download permission)

## 7. Daily log

One line per day: date, branch name, work done.

| Date | Branch | Work done |
|---|---|---|
| 10-11-2026 | incentive_engine_ui_10-11-2026 | Two-tab layout ("Plan a discount" and "Schemes"); two setup fixes; target.md created |
| 12-11-2026 | incentive_engine_upgrade_12-11-2026 | Did it work? (all schemes); customer-readiness condition; merged team upgrade; schemes ending soon; Board note and trade notice drafts; growth check; 283 tests |
| 13-11-2026 | berth_capacity_13-11-2026 | Billing check and competitor watch reviewed and tested; duplicates removed; berth capacity check; shared budget pool; rebate claims; 298 tests |
| 14-11-2026 | settlement_list_14-11-2026 | Monthly settlement list; ship stays rebuilt; NMPA berth capacity; public ship sizes in refresh; NMPA cost per tonne; turnaround benchmark; daily-report back-fill; approval route (references, nothing unconfirmed enforced); scheme history; Citizen's Charter standards; customer name review; prepare a claim from the settlement list; one-page brief on request; net benefit of schemes; uploads 13-11 pool and claims; 315 tests |
| 17-11-2026 | board_note_17-11-2026 | Board note drafts with earlier schemes, net per tonne, berth room, approval route; NMPA data request; compare scheme designs; customer call sheet; NMPA circulars; container rebate history from NMPA notices; merged Bhaskar's work; 414 tests |
| 18-11-2026 | visual_product_18-11-2026 | Charts-first product layout for Incentive Engine and Trade Intelligence; 21 new charts; stars on real-data tabs; data request from site visit; KPI tiles, treemap, waterfall, risk map, bullets, funnel, Sankey, port map; 416 tests |
| 24-11-2026 | ministry_bps_24-11-2026 | Ministry Basic Port Statistics 2024-25 extracted for NMPA: cargo by country (imports, exports), commodity traffic 2022-25, commodity history 1991-2025, waiting by reason, berths, and all-port benchmarks (turnaround by commodity, port vs non-port waiting, berth occupancy, income and cost per tonne); plus the Ministry's Update on Indian Ports Sector (31.03.2025): NMPA coal split (thermal, coking, other), LPG and TEUs, and NMPA berth projects (Berths 9, 13, 14, 15, 16); totals checked; coal classification confirmed (all coal +6%, not a jump); provisional vs final totals and swapped Chennai/Kamarajar labels noted; data.gov.in NMPA traffic 1974-75 to 2019-20 added (licence checked: NDSAP / GODL, commercial use with attribution; 46 years consistent, 29 overlapping years match the Ministry exactly) and joined into one overseas/coastal series to 2025-26 |
| 24-11-2026 | weather_test_24-11-2026 | NASA POWER daily weather (licence CC BY 4.0 checked) tested in research/weather_test/ only: same model with and without weather on unseen months; weather made departure-slip, berthing, sailing and waiting estimates slightly worse (+3% to +9% error); not added to the platform; re-run once monsoon-season reports or NMPA stoppage records are available |
| 24-11-2026 | sagar_aankalan_24-11-2026 | New tab: Sagar Aankalan cockpit (NMPA in the Ministry's Logistics Port Performance Index): LPPI-style replica for the 12 major ports from Ministry Tables 2.1.20-2.1.23 (TOPSIS; half level, half year-on-year improvement; equal weights assumed until the official weights are read); matches the official 2024-25 order in 2 of 3 groups (containers exactly: Deendayal, NMPA, Paradip); NMPA 4th of 9 in liquid bulk (biggest drag: waiting before berthing 25.3 h vs 13.0 h middle port), 5th of 9 dry bulk, 2nd of 4 containers; this year so far vs last year from NMPA's monthly statements; turnaround the rest of 2026-27 needs (41.1 h vs 45.5 h so far); what-if sliders; 11 new tests (427 passing) |
| 24-11-2026 | sagar_aankalan_24-11-2026 | Cockpit updated with the official LPPI 2024-25 report (uploaded; read from its images): official weights per cargo type (Tables 1-3) and official scores of all ports (Tables 6, 8, 9) saved as data; section 1 now shows the official result (NMPA: containers 2nd of 5, 54.70; liquid bulk 5th of 12, 40.94, 3rd of 10 major ports; dry bulk 16th of 20, 46.66, 7th of 9 major ports); replica calibrated against the official scores (indicators only, average order agreement 0.77; containers 1.00); Kolkata and Haldia combined as Syama Prasad Mookerjee Port; zero idle time read as not reported; 430 tests passing |
| 24-11-2026 | anomaly_alerts_24-11-2026 | Anomaly Detection rebuilt on real data as 'Alerts and delay explanations' (simulated page removed): seven written rules (long wait vs same cargo, customer not ready, berth queue, long stay vs same cargo and berth, departure slip, cargo falling, records to check); every alert gives the comparison, NMPA's stated reason, customer, agent, what to check and the source; thresholds set from the data (81% of ships sail on the day given; slips over 10 days and stays over 20 days become records to check); waiting events identical to Trade Intelligence (595 events, 1,630 ship-days); charts: why ships wait by month, whose unreadiness costs most (MRPL 270 ship-days); last 90 days: 19 high, 16 medium, 6 records to check; 10 new tests (440 passing) |
| 24-11-2026 | tab_layout_24-11-2026 | Each subject in one tab only (content analysed where it appeared twice): customer-name confirmation workflow moved from Incentive Engine to Trade Intelligence > Customers (replacing a small read-only note); ship turnaround benchmark and Citizen's Charter standards moved from Incentive Engine to Sagar Aankalan (section 5); cargo-falling alerts removed from Anomaly Detection (Trade Intelligence's Action list has them); Incentive Engine 'Start here' tiles now incentive-only (schemes in force / due for review, rebate claims waiting, estimated wharfage, key customers at risk); 'Cargo lost to other ports' kept in Incentive Engine after analysis (an incentive opportunity list: wharfage at stake, next step, reason-to-action); layout tests added; 444 passing |
| 24-11-2026 | trade_countries_24-11-2026 | Trade Intelligence > Cargo & ports: new section 'Where our cargo comes from and goes to' (Ministry Basic Port Statistics 2024-25, Tables 2.1.6-2.1.7, all countries; scripts/extract_bps_countries.py): 12 largest partner countries by cargo; how much each cargo depends on one country (fertiliser 62% Russia, other coal 55% Russia, thermal coal 50% Indonesia; iron ore exports 100% China); other countries already trading the same cargo through India's major ports (backup sources for imports, markets to win for exports); 142 publication spellings merged into 99 countries; a doubtful published value (8,031 kt of crude from Pakistan) flagged and never offered as a source; 7 new tests (451 passing) |
| 24-11-2026 | ministry_fetch_24-11-2026 | scripts/fetch_ministry_port_statistics.py: downloads the Ministry's public Basic Port Statistics editions (finds them on the Ministry's listing pages; two verified links as fallback), politely, with a download log and SHA-256; extracts and checks each year's country tables and builds one multi-year file; --from-folder for PDFs downloaded by hand; extract_bps_countries.py made year-independent (tables found by title, NMPA/NMPT column by header; reproduces 2024-25 exactly); 4 new tests (455 passing) |
| 24-11-2026 | chairperson_report_24-11-2026 | Executive Dashboard rebuilt on real data as the Chairperson's monthly report (simulated page removed): 4 headline tiles (target 54.3% done, 4.84 MMT a month needed; turnaround 45.5 h vs 41.1 h needed; serious delay alerts; 53% of waiting on the customer's side), 8 subject cards each naming the tab with the detail, decisions this month with a lead (distinct, no customer twice), and a PDF for the Chairperson; every headline taken from the owning module's own function, so numbers always agree; the meeting notes' '28.80 MMT' and '4.84 MMT' explained (cargo done so far, and cargo needed per month); 6 new tests (461 passing) |
| 24-11-2026 | official_customers_24-11-2026 | Trade Intelligence > Customers: new section 'Official figures from NMPA' from NMPA's berth-wise statistics 2025-26 (shared by NMPA; data/nmpa_shared/, kept out of GitHub): tonnes by named party (MRPL 23.4 MT, MCTPL 5.7, KIOCL 5.7, UPCL 2.3, HPCL 2.2...), who each main cargo depends on (crude 100% MRPL, iron ore 84% KIOCL, LPG 72% HPCL, limestone 90% JSW, cement 61% Ambuja), and NMPA's statement against the daily reports: agree for crude, POL products and limestone; different roles for coal (berth operators MCTPL/UPCL vs coal owners) and LPG; iron ore and cement differ (questions for NMPA). Importer checks all 11 totals and the grand total (50,049,129 t) and refuses bad data; 6 new tests (467 passing) |
| 24-11-2026 | no_duplicates_24-11-2026 | Whole-platform duplication check (all sections, all data routes, all data files): the customer-account form (owner, stage, reason, follow-up) existed in both Trade Intelligence and the Incentive Engine, editing the same record; kept only in Trade Intelligence > Customer detail (it has every field), the Incentive Engine now only shows owners and stages and points there; an unused NMPA-only country file (superseded by the all-countries file) deleted; 'Who each main cargo depends on' renamed 'How much each cargo depends on one customer' to stand apart from the country chart; checked and kept (not duplicates): foreign/coastal ships vs overseas/coastal tonnes, incentive review notes vs trade alert responses (separate records), estimated vs official customers; 2 tests stop duplication returning (469 passing) |
| 24-11-2026 | statement_check_24-11-2026 | Trade Intelligence > Data & checks > Checks against official figures: the platform's monthly figures (read from NMPA's PDF statements) checked line by line against NMPA's own Excel statement for March 2026: all 21 cargo lines identical on every field (ships, tonnes, same month last year, previous-year ships; month total 4,167,152 t) and all 61 container lines identical (TEU and tonnes, month and year to date); empty containers rightly left out. Found two mislabelled columns in port_cargo_monthly.csv (vessels_prev_year = previous year to date; pct_variation_yoy = year-to-date change): nothing on screen used them as monthly; meanings documented, one misleading label corrected, a test locks the meaning in; works for any month NMPA sends as Excel; 5 new tests (474 passing) |
| 24-11-2026 | ship_size_24-11-2026 | Trade Intelligence > Cargo & ports: new section 'Ship size per cargo' (TI-4): average tonnes per ship per cargo (all tonnes / all ships), Nov 2025-Oct 2026 against Nov 2024-Oct 2025, from NMPA's monthly statements (58 months, 2021-2026; March 2026 checked identical to NMPA's Excel); main cargos only in the headline: iron ore exports +12%, LPG +10%, coal +5%, crude +5% (about 101,000 t per ship), POL product exports -21% (more, smaller ships: 161 to 186); mixed categories (other cargo, other liquids, petrochemicals) marked and kept out of the headline; month-by-month view with 12-month average for any cargo; 6 new tests (480 passing) |
| 24-11-2026 | berth_room_24-11-2026 | Incentive Engine (IE-1 + IE-2), from NMPA's berth-wise statistics 2025-26: the berth check now uses NMPA's official occupancy and official berth tonnes (the daily-report count overstated time busy at 9 of 17 berths, e.g. Berth 4: 12% official vs 71% estimated, because any ship, tug or idle craft made the whole day busy); new 'Room at each berth' chart and table under Plan a discount: official 2025-26 tonnes against NMPA's usable capacity (31-3-2025): Berth 16 133%, Berth 8 113%, Berth 13 102% (above usable capacity), most room open to other cargo at the SPM (3.8 MT) and Berths 10-11 (2.3-2.4 MT); who can use each berth shown (Berth 15 UPCL captive, 14 container concession, 16 MCTPL concession; 9 and 13 planned changes), so captive room is never offered to other cargo; 7 new tests (487 passing) |
