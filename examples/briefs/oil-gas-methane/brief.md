# Weekly Research Brief | 2026-11-23 to 2026-11-29

_Prepared for Example Reader (fictional) · Coverage Monday 2026-11-23 to Sunday 2026-11-29 (America/New_York) · 726 items screened_

## A. This week

The paper closest to your work this week merges aerial methane detections into a source-level inventory for 64 natural gas compressor stations and finds annual emissions 84% above the bottom-up estimate [B1]. Two satellite papers follow: a TROPOMI inversion for ten Southeast Asian countries that finds rice and livestock emissions well above UNFCCC reports [B2], and an operational machine-learning detector for public multispectral imagery whose alerts led to verified fixes at six persistent emitters [B3]. On methods, a deep-learning estimator lowers emission-rate error for aircraft plume imagery without wind data [B4]. Dates to keep: EGU27 abstracts are due 12 January [E1] and EDF Climate Corps applications close 20 December [F1].

- **Counts:** 8 papers (plus 1 title only) · 2 from other journals and preprints · 1 conference item · 1 opportunity

## B. New papers: Key journals

### [B1] Reconciliation through Integration: A Source-Level Bayesian Framework for Developing Measurement-Integrated Methane Inventories
- **Source:** Environmental Science & Technology · Article type not stated · Published online 2026-11-23 · <https://doi.org/10.1021/acs.est.6c14604>
- **Summary:** The authors treat bottom-up inventories and top-down aerial measurements at midstream natural gas facilities as complementary evidence. A source-level Bayesian framework builds bottom-up priors for each source category, updates them with attributed aerial detections and propagates them to annual estimates by Monte Carlo simulation. Across 64 compressor stations, the measurement-integrated annual estimates were 84% higher than the bottom-up inventory; compressor vents (rod packing and seal vents) and leakage through blowdown and isolation valves accounted for 90% of the asset-level revision. (Summary from the indexed abstract.)
- **Relevance:** High — turns aerial snapshots into annual, inventory-comparable estimates, the comparison at the center of your work.

### [B2] Satellite Quantification of Methane Emissions from Individual Countries in Southeast Asia: Roles of Dry and Wet Seasons
- **Source:** ACS ES&T Air · Article type not stated · Published online 2026-11-26 · <https://doi.org/10.1021/acsestair.6c00300>
- **Summary:** TROPOMI observations and analytical inversions at up to 0.25° × 0.3125° resolution were run separately for the dry (October 2021–April 2022) and wet (May–September 2022) seasons over ten countries. The best estimate of annual total emissions is 47.9 (44.5–51.4) Tg a⁻¹, of which 27.8 Tg a⁻¹ is anthropogenic; anthropogenic emissions rise from 24.2 Tg a⁻¹ in the dry season to 32.8 Tg a⁻¹ in the wet season, largely from rice, livestock and previously overlooked oil and waste emissions. Rice and livestock emissions exceed UNFCCC reports by 64% and 53%.
- **Relevance:** High — a national-scale satellite inversion checked against UNFCCC reporting, the same inversion-versus-inventory logic you use, though oil and gas is a small share here.

### [B3] Artificial Intelligence for Methane Detection: From Continuous Monitoring to Verified Mitigation
- **Source:** Environmental Science & Technology · Article type not stated · Published online 2026-11-25 · <https://doi.org/10.1021/acs.est.6c06060>
- **Summary:** MARS-S2L is a machine-learning model that detects methane emissions in publicly available multispectral satellite imagery, trained on a curated set of over 80,000 images. It provides detections every 2 days and identified 78% of plumes with an 8% false-positive rate at 697 previously unseen sites. Run operationally, it has issued 2,776 notifications in 25 countries and led to verified mitigation of six persistent emitters, including a superemitter in Algeria that had released about 27,500 tonnes of methane a year for at least a decade.
- **Relevance:** High — super-emitter detection at scale, followed through to verified mitigation.

### [B4] A deep learning-driven emission estimator utilizing a mixture of experts for local wind speed situations applied to high-resolution methane imagery
- **Source:** Atmospheric Measurement Techniques · Research article · Published online 2026-11-25 · <https://doi.org/10.5194/amt-19-7815-2026>
- **Summary:** A convolutional neural network with a mixture-of-experts architecture estimates point-source emission rates from methane imagery without auxiliary wind speed, trained on large-eddy-simulation plumes embedded in AVIRIS-NG background scenes. Without external wind information it reaches a mean absolute percentage error of 5.65% for scenes with emission rates above 100 kg h⁻¹, a 40% improvement over earlier implementations, and is almost unbiased across emission rates and wind speeds. Results are on synthetic scenes.
- **Relevance:** High — emission-rate quantification for aircraft plume imagery, where wind uncertainty usually dominates.

### [B5] Linking Methane Emission Reductions To Design and Operational Changes at a US Landfill
- **Source:** ACS ES&T Air · Article type not stated · Published online 2026-11-24 · <https://doi.org/10.1021/acsestair.6c00226>
- **Summary:** Airborne and satellite remote sensing tracked methane point-source emissions at a municipal solid waste landfill in Monterey, California, while its gas collection system and work face changed. Spatial information in the observations was used to attribute emissions, showing that well installation and intermediate cover at new waste areas reduced emissions over short time scales.
- **Relevance:** Medium — the same point-source imaging and attribution approach used to verify mitigation, applied to waste rather than oil and gas.

### [B6] Radiative Constraints on VIIRS Nighttime Detectability of Lower-Tropospheric Methane
- **Source:** Atmospheric Measurement Techniques · Research article · Published online 2026-11-23 · <https://doi.org/10.5194/amt-19-7667-2026>
- **Summary:** A MODTRAN6 sensitivity study tests whether the VIIRS M12 channel (3.7 µm) can detect nighttime methane plumes in the lower troposphere. Plumes confined to the shallow nocturnal boundary layer give a negligible signal; at native pixel scale, detection (SNR ≥ 2) is probable only for an extreme scenario at 9× the baseline concentration, and surface emissivity uncertainty (0.185 K) exceeds instrument noise and sets the detection floor.
- **Relevance:** Medium — defines the limits of nighttime emitter detection with an operational sensor.

## C. New papers: Field journals

### [C1] Isotope evidence for changing methane sources at high northern latitudes
- **Source:** Proceedings of the National Academy of Sciences · Article type not stated · Published online 2026-11-23 · <https://doi.org/10.1073/pnas.2532176123>
- **Summary:** Isotope source signatures derived from high- and mid-northern-latitude observations shifted after 2007 by −3.6 to −5.1‰ at high northern latitudes and by −0.4 to −0.9‰ at mid-northern latitudes, which the authors find was likely caused by a shift from thermogenic and pyrogenic to microbial sources. They suggest current inverse models may underestimate the shift between fossil and microbial emissions at high northern latitudes.
- **Relevance:** Medium — an isotopic constraint on the fossil share of methane that inversions and inventories need to match.

### [C2] Temperature-dependent kinetic isotope effects in methane reactions with OH and Cl reshape atmospheric sink fractionation
- **Source:** Proceedings of the National Academy of Sciences · Article type not stated · Published online 2026-11-25 · <https://doi.org/10.1073/pnas.2520978123>
- **Summary:** First-principles calculations give temperature-dependent kinetic isotope effects for methane isotopologues reacting with OH and Cl over 100 to 500 K. In the EMAC chemistry–climate model they produce systematically different sink fractionation factors than temperature-invariant values, with the largest differences for chlorine oxidation in the cold upper troposphere and stratosphere.
- **Relevance:** Medium — changes the sink correction used when isotopes separate fossil from biological methane.

**Also noted (title only):**
- [Seasonal Variations in Methane Mole Fraction and Stable Isotope Ratios in Debrecen, Hungary: Characterizing Urban Emissions](https://doi.org/10.1016/j.atmosenv.2026.122522) · Atmospheric Environment · Online 2026-11-28

## D. Other journals and preprints

### [D1] GEOS-Chem-hyd: enabling source-oriented sensitivity analysis with GEOS-Chem
- **Source:** Geoscientific Model Development · Model description paper · Published online 2026-11-25 · <https://doi.org/10.5194/gmd-19-11243-2026>
- **Summary:** Hyperdual-number sensitivity analysis is built into GEOS-Chem, computing first- and second-order sensitivities of concentrations to emissions simultaneously and avoiding finite-difference errors; results agree with GEOS-Chem version 14.0.0-rc.3 within expected error. The demonstration covers nitrogen oxide effects on ozone and aerosols, at about four times the computational cost of a standard GEOS-Chem run.
- **Relevance:** Medium — exact emission sensitivities in the model behind many methane inversions, although shown here for air quality, not methane.

### [D2] Operational data disclosure shapes satellite verification of power-plant CO2 emissions
- **Source:** Preprint (EarthArXiv) · Posted 2026-11-24 · <https://doi.org/10.31223/x5hf9z>
- **Summary:** Using US satellite benchmarks, US and European generation and emissions records, Sentinel-5P NO2 matchups and simulations across 11,543 stations, the authors ask when satellites reduce the error in annual emission changes at power plants. With routine US generation records, archived EMIT retrievals give no gain (−3.3%) and ground references beat satellites by 14 to 32 percentage points. Without hourly plant-load data, even idealized sensors detect a single plant's misreporting (at 80% statistical power) only when it exceeds 70%, compared with 6.3% when hourly load is available. Not yet peer reviewed.
- **Relevance:** Medium — a test of when satellite plume imaging adds value over reported data, for CO2 rather than methane.

## E. Conferences

### [E1] EGU General Assembly 2027: abstract deadline
- **Event:** EGU General Assembly 2027 (EGU27) · 4–9 April 2027 · Austria Center Vienna, Vienna, Austria, and online
- **What:** Call for abstracts open since 2 November 2026; abstracts due 12 January 2027, 13:00 CET
- **Key date:** 2027-01-12 (Reminder)
- **Link:** <https://www.egu27.eu/>
- **Summary:** The European Geosciences Union's annual meeting in Vienna is taking abstracts until 12 January 2027.
- **Note:** The page asks for financial support applications by 1 December, which is today.

## F. Opportunities

### [F1] Climate Corps® US Fellows
- **Kind:** Fellowship
- **Who:** Environmental Defense Fund · host organizations across the United States (remote, hybrid or on site) · 10 to 12 weeks between June and September, plus a virtual Foundations Week in late May
- **Who can apply:** Graduate degree and certificate students who are eligible to work in the United States during the summer
- **Deadline:** 2026-12-20, 11:59pm PT (Reminder)
- **Link:** <https://business.edf.org/climate-corps/fellows/us/>
- **Summary:** A paid summer fellowship (hosts pay at least $1,400 per week, plus $1,400 for Foundations Week) on climate and energy projects such as greenhouse gas accounting and net-zero roadmaps; candidates state preferences from the list of 2027 host projects.

## Run notes

- Window: Mon 2026-11-23 to Sun 2026-11-29 (America/New_York). Run date: 2026-12-01.
- Screened: 673 journal items from 18 journals, 32 discovery results (27 journal papers, 5 preprints, kept from 137 search results), 0 watch pages, 8 conferences (6 official pages opened), 21 Grants.gov opportunities, 4 funder sources (3 pages opened; NOAA CPO blocked) plus the DOE HGEO solicitations page, 4 opportunity pages and 2 opportunity searches, policy searches for 5 organizations.
- Verification: standard; 7 of 10 papers reported from records ([B1]–[B3], [B5], [C1], [C2], [D2]); pages opened for [B4], [B6] and [D1].
- Not reachable: pubs.acs.org for the Top item [B1] (indexed abstract used); ScienceDirect for the title-only Atmospheric Environment entry; the EarthArXiv page for [D2] did not render (record used); agu.org and annual.ametsoc.org (AGU and AMS meetings not checked); cpo.noaa.gov; iea.org; unep.org. Three Crossref calls failed during collection and were retried; no journal was left empty.
- Not verified: a possible new IEA report, "Pledges to Progress 2026" (oil and gas company methane commitments); iea.org was blocked, so its date and content are unchecked.
- Dropped after checking the page: "Sparse-view TDLAS tomography of three-dimensional methane plumes with a hierarchical multiscale Gaussian representation" (Optics Letters); the publisher page dates it 2026-12-01, after the window.
- Checked, nothing new: Funding (no Grants.gov record new in the window or relevant and closing within 45 days; NSF GEO Core, NASA solicitations, DOE methane and HGEO pages) · Policy (no report or decision from EPA, UNEP IMEO, IEA, CCAC or the European Commission verified in the window) · Atmospheric Chemistry GRC 2027 (applications due 2027-07-04, recorded) · NOAA GMAC, CanCH4 Symposium, EEMDL, IWGGMS (no 2027 announcements) · DOE SCGSR (closed) · NCAR Graduate Visitor Program (closed 2026-11-09) · NASA OSTEM internships (summer 2027 deadline 2027-03-01, recorded).
- Skipped as previously reported: 0 (first run).
- Suggestions: add the keywords "methane sources", "methane budget" and "methane detection" (they would have caught [C1] and [B6], which scored 0); move "inverse modeling" and "inverse modelling" to an adjacent topic, since they pulled 13 off-topic geophysics and engineering papers into discovery; add "beef cattle" and "rice paddy" to exclude_keywords; consider OpenAlex topic ids for a topic feed and the CIRA inverse-modeling summer school page as an opportunity source.
