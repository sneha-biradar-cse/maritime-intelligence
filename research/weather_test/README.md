# Weather test: NASA POWER daily weather for New Mangalore Port (research only, NOT used by the platform)

Label wherever shown: "NASA POWER gridded weather estimates, not NMPA weather-station measurements."
Not live weather, and not proof that port operations stopped.

## Data
- File: nasa_power_new_mangalore_daily_2024_2026.csv (original download kept beside it, unchanged)
- Source: NASA Langley Research Center, POWER Project, daily point API, MERRA-2 source
- Point: latitude 12.92, longitude 74.81 (Panambur). Grid cell 0.5 x 0.625 degree; its average elevation is 162.98 m,
  so the cell is mostly land and its wind understates conditions at sea.
- Parameters: PRECTOTCORR precipitation corrected (mm/day); WS10M wind speed at 10 m (m/s); WS10M_MAX maximum wind
  speed at 10 m (m/s); WD10M wind direction at 10 m (degrees). Dates in local solar time (LST).
- Missing-value code: -999 (none present). Coverage: 2024-01-01 to 2026-11-20, 1,055 days, no gaps or duplicates.
- Downloaded by Sneha B. on 24-11-2026 from:
  https://power.larc.nasa.gov/api/temporal/daily/point?parameters=PRECTOTCORR,WS10M,WS10M_MAX,WD10M&community=RE&longitude=74.81&latitude=12.92&start=20240101&end=20261120&format=CSV
- Plausibility: annual rainfall about 4,500 mm (2024, 2025); June-September 3,609 mm (2024), 3,305 mm (2025),
  1,943 mm (2026, unusually dry; not verified against another source).

## Licence and citation (checked 24-11-2026)
- NASA POWER: no restrictions on use, access or download; NASA asks users to cite the POWER Project; licence
  Creative Commons BY 4.0 (https://registry.opendata.aws/nasa-power/). NASA material must not suggest NASA endorsement
  (https://www.earthdata.nasa.gov/learn/use-data/data-use-policy).
- Required citation (https://power.larc.nasa.gov/docs/referencing/): "The data was obtained from the National
  Aeronautics and Space Administration (NASA) Langley Research Center (LaRC) Prediction of Worldwide Energy Resource
  (POWER) Project funded through the NASA Earth Science/Applied Science Program."
- Project governance: a foreign source; using it brings data in and sends no NMPA data out. Sidesh Sir to confirm it is
  acceptable before any production use.

## Test (weather_study.py; output in results_2026-11-24.txt)
Same ridge model with and without weather (rain, mean and maximum wind, heavy-rain flag; same day and day before),
scored month by month on months the model has not seen (rolling origin), against 334 NMPA daily reports
(Sep 2025 to Nov 2026).

| Question | Cases | MAE without weather | MAE with weather | Change |
|---|---|---|---|---|
| Departure slip vs ETD given 0-1 day before (days) | 1,235 | 1.428 | 1.556 | +9.0% (worse) |
| Daily berthings | 269 days | 1.282 | 1.356 | +5.8% (worse) |
| Daily sailings | 269 days | 1.343 | 1.385 | +3.1% (worse) |
| Ships waiting at anchorage | 269 days | 1.219 | 1.265 | +3.8% (worse) |

Result: weather did not improve any estimate. Do NOT add it to the platform.
Reasons: (1) the daily reports start in Sep 2025, missing the 2024 and 2025 monsoons, and 2026 was dry: only 2 report
days had heavy rain (50 mm or more); (2) the grid cell is mostly land; (3) NMPA's reports never give weather as a
waiting reason (1,052 ship-days of waiting: want of berth 294, receiver not ready 279, shipper not ready 216...).
Note: an earlier keyword search matched "WIND" inside "NON-WINDOW VESSEL"; those 18 rows are not weather.
Signal to watch, not proof: departures due on a heavy-rain day slipped 2.27 days on average vs 0.80 (only 11 cases).

## Re-run when
- daily reports for the 2024 or 2025 monsoon are added (the archive goes back further), or after the 2027 monsoon;
- NMPA shares its weather-stoppage records (data request, dataset 7): the right target for this test;
- a sea-state source with confirmed reuse terms is available (waves matter more than rain for pilotage).
