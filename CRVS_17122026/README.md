# CRVS - civil registration and vital statistics

Roadmap indicators 17 (birth registration) and 18 (death registration).
Schema, source order and design rules: `schema.py` docstring.

```bash
python -m indicators.crvs.pipeline mauritius      # one source; --all for every one
python -m indicators.crvs.tests.test_offline      # offline tests
```

Two kinds of figure, never chained: **register counts** (events recorded by the
civil register, `survey_type = civil_registration`) and **survey shares** (children
whose birth is registered: DHS, MICS, census).

## What is collected (2026-12-17)

45,538 rows, 53 countries, 1900-2025, 259 sources. Countries with: children whose birth is registered (surveys) 44; registered births 37; birth registration completeness 15; registered deaths 37; death registration completeness 15; registered marriages 24; registered divorces 13; deaths by cause 8.

Marriages, divorces, causes of death and deaths by age go beyond the roadmap (user's decision, 16 December 2026).
Registries, justice ministries and courts are accepted sources; `data_owner` says who produced the figure.

| Reader | Sources |
|---|---|
| `survey_rounds.py` + `rounds.py` | birth registration tables of 156 DHS, MICS and similar rounds, read from the PDFs the health indicator retains |
| one module per yearbook (`*_etat_civil`, `kenya_crs`, `tanzania_rita`, `nigeria_npc`, ...) | register counts in statistical yearbooks already retained |
| `vital_reports.py` | 16 vital statistics reports and yearbooks of 14 countries, kept in `source_data/` |
| `_events.py` | marriages, divorces, causes of death and deaths by age from the `vital_reports.py` sources |
| `registry_reports.py` | registry and civil status reports: Algeria, Benin 2022-2023, Cote d'Ivoire yearbook, Ghana deaths 2022, Niger 2011 |
| `registry_reports_2.py` | Cabo Verde 2006-2021, Libya 2016-2022, Morocco (marriages and divorces only) |
| `south_africa_releases.py` | Stats SA births to 2024 (P0305), marriages and divorces 2003-2024 (P0307), deaths and causes 1997-2024 (P0309.3) |
| `registry_reports_3.py` | Mozambique 2019-2025, Sierra Leone 2020-2022, Cameroon 2018, Angola 2017-2019, Djibouti-ville 2000-2011 |
| `registry_reports_4.py` | Equatorial Guinea 2023-2024, Ghana births 2010-2022, mainland Tanzania 2020-2023, Mali and Senegal censuses |
| `registry_reports_5.py` | earlier years: Tunisia 1979-2018, Botswana 2001-2017, Zambia 2013-2016, DR Congo, Cote d'Ivoire 2014-2019, Nigeria 2014-2016, Sudan 2015-2017 |
| `survey_rounds_2.py` | Comoros MICS 2022, Cameroon DHS 2018, Tanzania AIS 2003, DHS 2004 and census 2022 |
| `egypt_capmas.py`, `sao_tome_mics_birthreg.py` | Egypt in Figures 2019, 2020, 2024; MICS 2014 and 2019, retained by other indicators |
| `mauritius_vital.py`, `seychelles_vital.py`, `ghana_dhs_2022_birthreg.py` | the first three sources |

## Things to know before using the figures

* **`time_basis`** says whether a count is by year of registration or of occurrence. Zimbabwe 2023: 627,190
  births registered, 134,597 of them born that year. `not_stated` means the publication does not say.
* **Completeness can exceed 100** (Botswana, Kenyan counties, Malawi): the denominator is a projection.
* **Tunisia's deaths change basis**: as registered to 2018, corrected by INS for under-registration from 2019 (flagged).
  Divorces are by judicial year.
* **Mozambique 2025 is not comparable with 2019-2024**: it counts the electronic register alone. 2024 is kept from the
  edition that counts both registers (172,818 births; the next edition prints 107,763).
* **Births of all ages**: Angola, Nigeria 2016 and Tanzania's Table 4.1 count everyone registered in the year. The
  `population` column says so.
* **Equatorial Guinea** counts events reported by health facilities and local councils, not the civil register.
* **Tanzania's chart of marriages** repeats its chart of divorces, so marriages of 2020 are missing.
* **Misprints are kept and flagged**, e.g. Rwanda male births 2025, Cote d'Ivoire deaths 2022, Seychelles deaths 2019
  in the Statistical Abstract. A row flagged as a misprint is never preferred when another source has the figure.
* **Lesotho deaths by sex are not collected**: the report contradicts itself on which column is male.
* **Never sum `deaths_by_cause`**: tables mix cause groups with the causes inside them, and some list only the leading causes.
* **Marriages and divorces are what the authority registers.** Unregistered unions are not counted, and Morocco's divorces
  are deeds plus court rulings. Do not rank countries on them.
* **Algeria**: births and deaths to 2019 are corrected for under-registration, from 2020 they are the raw register (flagged).
* **Libya** counts Libyans only. Marriages of 2021 (133,359) look wrong in the source; kept and flagged.
* **Cabo Verde** deaths are by municipality of residence to 2014 and by municipality of death from 2015.
* **South Africa** is read from the Internet Archive's public copies, as statssa.gov.za shows a bot check. National
  deaths from 2003 include late registrations (2024 edition); deaths by age, sex, province and cause are as first
  published, so they add up to slightly less. Not read: districts, age of spouses, leading causes by age and province.
* **Breakdown codes** `EDU_PUB_`, `ETHNICITY_`, `RELIGION_`, `LANGUAGE_` are built from the published label. They
  identify a row within its country; they do not say that two countries' labels mean the same.

## Not done

* **No figure yet:** Eritrea. **Morocco** has no register count of births or deaths.
* **A survey figure but no register count of births** (searched 16-17 December 2026, Internet Archive included): Burundi,
  Chad, Comoros, Ethiopia, Gambia, Guinea-Bissau, Liberia, Madagascar, Mali, Mauritania (deaths only), Sao Tome and
  Principe, Senegal, Somalia,
  South Sudan, Togo. South Sudan's report on deaths by cause 2019-2024 is modelled, not registered, so it is not read. Burundi's quarterly bulletins cover Bujumbura only; Madagascar has district reports only.
* **Found but not obtained:** Gabon 2022, Cabo Verde 2022, Benin 2024, Mali 2024, Egypt's marriage and divorce bulletins.
* **Retained but not read:** Chad DHS 2004 (prints no registered total), Malawi DHS 2000 (asks about awareness only), Sao Tome 2008,
  Guinea-Bissau MICS 2000; Tunisia's deaths by governorate 1999-2001 (the 2001 columns are garbled); district annexes of Kenya, Rwanda and Malawi; Namibia's regional tables
  (printed sideways); census tables (Angola 2014, Cote d'Ivoire 2014, Guinea, Zimbabwe 2022, ...).

`source_inventory.txt` is the keyword scan of retained PDFs that the sources were picked from.
