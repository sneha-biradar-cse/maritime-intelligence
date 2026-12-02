# Ministry of Ports: Basic Port Statistics of India 2024-25 (extracted)

Source: Ministry of Ports, Shipping & Waterways, Transport Research Wing, "Basic Port Statistics of India 2024-25"
(https://shipmin.gov.in/sites/default/files/BPS%202024-25_compressed.pdf). Figures in '000 tonnes unless stated.

| File | Table | Content |
|---|---|---|
| major_ports_overseas_cargo_by_country_2024_25.csv | 2.1.6, 2.1.7 | Overseas cargo by country and cargo group, NMPA and all major ports (every country; made by scripts/extract_bps_countries.py). Replaces an earlier NMPA-only file |
| nmpa_commodity_traffic_2022_2025.csv | 2.1.3 | NMPA cargo by commodity: overseas and coastal, unloaded and loaded, 2022-23 to 2024-25 |
| nmpa_commodity_timeseries_1991_2025.csv | 3.2.3 | NMPA cargo by commodity group, 1991-92 to 2024-25 |
| nmpa_preberthing_reasons_2024_25.csv | 2.1.25 | NMPA waiting before berthing, by ship type and reason (hours) |
| nmpa_berths_2025.csv | 1.4 | NMPA berths: cargo, draft, quay length, largest ship (DWT), occupancy 2023-24 and 2024-25 |
| major_ports_preberthing_port_vs_nonport_2023_2025.csv | 2.1.24 | Waiting before berthing, port account vs non-port account, all major ports (hours) |
| major_ports_turnaround_by_commodity_2023_2025.csv | 2.1.21 | Turnaround time by commodity, all major ports (hours; pilot boarding to de-boarding) |
| major_ports_berth_occupancy_2013_2025.csv | 2.1.26 | Average berth occupancy (%), all major ports, 2013-14 to 2024-25 |
| nmpa_commodity_traffic_detailed_2021_2025.csv | Update, Annexure-I | NMPA cargo with LPG, thermal, coking and other coal, containers and TEUs shown separately, 2021-22 to 2024-25 (P) |
| nmpa_port_projects_2025.csv | Update, Appendices I-II | NMPA berth projects (Berths 9, 13, 14, 15, 16) with capacity, cost and status at 31.03.2025 |
| ogd_nmpa_traffic_overseas_coastal_1974_2020.csv | data.gov.in, Table 5 | NMPA traffic 1974-75 to 2019-20: overseas and coastal, loaded and unloaded (attribution in the matching .ATTRIBUTION.txt) |
| nmpa_overseas_coastal_1974_2026.csv | combined | One continuous NMPA overseas/coastal series 1974-75 to 2025-26, with the source of every year and the coastal share |
| major_ports_indicators_by_commodity_2023_2025.csv | 2.1.20-2.1.23 | All 12 major ports by commodity, 2023-24 and 2024-25: waiting before berthing, turnaround, idle time at berth (hours), output per ship berth-day (tonnes). Made by scripts/extract_bps_indicators.py. Two publication typos treated as missing; the thermal coal row of 2.1.22 is damaged and not used |
| major_ports_finance_per_tonne_2022_2025.csv | 2.1.36 | Operating income, expenditure and surplus per tonne (Rs per tonne), all major ports |

## Checks done
- Country tables read by column position; every NMPA cargo group matches its printed total within ±3 ('000 t) except one noted below.
  NMPA overseas total from the country tables: 37.13 MT, against 37.28 MT in Table 7 (within 0.4%).
- Table 2.1.3: commodity rows add up to the printed totals (±2 rounding) in all three years.
- Table 3.2.3: commodity columns add up to the total in all 34 years.

## Notes and cautions
- Exports of "Other commodities" (incl. containers), Table 2.1.7: NMPA's country values add up to 2,054 but the printed total is 1,945.
  The country values were checked by eye against the page; the discrepancy is in the publication.
- Coal classification (confirmed with the Update on Indian Ports Sector, Annexure-I): NMPA "Coal" in Table 3.2.3 rises from 0.48 MT
  (2023-24) to 7.11 MT (2024-25) while "Others" falls from 16.90 to 10.54 MT. The Update shows why: 7.45 MT of "Other coal" in 2023-24
  (and 1.48 MT in 2024-25) is counted under "Others" in Table 3.2.3. All coal (thermal + coking + other) was 7.93 MT in 2023-24 and
  8.43 MT in 2024-25: real growth of about 6%. Combine all three coal lines before forecasting.
- Table 2.1.21: V.O. Chidambaranar "Other dry bulk" 2024-25 is printed as 195,571.75 hours (a typo in the publication); flagged in the file.
- Table 2.1.36 header says "Rs. in crores", but the values are rupees per tonne. Operating expenditure per tonne is the port's total
  running cost per tonne, not the extra cost of handling one more tonne.
- Small cargo values (under 500 tonnes) are rounded to 0 or 1 in the publication.

## Second source: Update on the Indian Ports Sector (31.03.2025)
Ministry of Ports, Transport Research Wing (https://shipmin.gov.in/sites/default/files/Update%20on%20Indian%20Ports%20Sector%20upto%2031.03.2025_0.pdf).
Use it for broader sector, coastal and overseas context, commodity detail and project status. Cautions found by cross-checking:
- Its 2024-25 figures are provisional (P). National totals differ from the final Basic Port Statistics: 1,602.56 MT vs 1,597.27 MT
  (non-major ports 747.71 vs 742.41 MT). Use the final figures in reports and label which publication each number comes from.
- Chennai and Kamarajar rows appear swapped in its Tables 20, 22, 23 and 25 (e.g. its "Chennai" turnaround 42.96, 46.38, 45.26,
  43.36 h is Kamarajar's in BPS Table 12). Check port labels before using its port-wise tables.
- NMPA's own totals agree in both publications (46.01 MT; turnaround 40.43 h; waiting 19.50 h).
- Both are annual, period-specific publications, not live feeds. Compare only matching definitions, cargo categories and periods
  (e.g. turnaround is measured from pilot boarding to de-boarding since 2018-19).

## Third source: Open Government Data Platform India (data.gov.in)
"Traffic handled at New Mangalore Port from 1974-75 to 2019-20" (Ministry of Ports, Shipping and Waterways; published 30/07/2021,
updated 13/06/2024). Released under the National Data Sharing and Accessibility Policy (NDSAP), whose licence is the Government Open
Data License - India (GODL): commercial use allowed with attribution, no implied endorsement, no official logos, no warranty
(Gazette notification, sections 3 to 7). Licence and catalogue page checked on 24-11-2026; screenshots kept in the project records.
Required attribution (GODL section 5), to show wherever this data appears:
  Ministry of Ports, Shipping and Waterways, 2021, Traffic handled at New Mangalore Port from 1974-75 to 2019-20, Open Government
  Data (OGD) Platform India, updated 13/06, https://www.data.gov.in/resource/traffic-handled-new-mangalore-port-1974-75-2019-20.
  Published under Government Open Data License - India: https://data.gov.in/sites/default/files/Gazette_Notification_OGDL.pdf
Checks: in all 46 years the parts add up to the totals; all 29 years that overlap Table 3.2.3 (1991-92 to 2019-20) match exactly.
Only fix made: stray spaces removed from five year labels (2014-15 to 2018-19).
Combined series: the overseas/coastal split for 2020-21 and 2021-22 is not in the files held (totals only); 2025-26 is provisional
(Ministry monthly report, March 2026). Coastal share in 2025-26 (26.0%) is the highest since 1980-81.

## Scripts (re-create or extend these files)
- scripts/fetch_ministry_port_statistics.py: downloads the Ministry's public Basic Port Statistics editions (default 2020-21 to 2024-25;
  --extras adds the LPPI report and the sector update), politely (robots.txt, a pause between requests, logged with SHA-256 in
  data/ministry_downloads.csv), then extracts every year's country tables and writes
  major_ports_overseas_cargo_by_country_all_years.csv. If the site refuses scripts, download the PDFs in a browser and use --from-folder.
- scripts/extract_bps_countries.py: the country-table extractor for any edition (finds the tables by title, NMPA's column by its
  header: NMPA since 2021, NMPT before). Every cargo group is checked against its printed total.
- Not fetched by any script (need permission or payment): NMPA's IPOS records, customs data, DGCI&S port-wise trade data.
