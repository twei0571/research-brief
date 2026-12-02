# Weekly Research Brief | 2026-11-23 to 2026-11-29

_Prepared for Example Reader (fictional) · Coverage Monday 2026-11-23 to Sunday 2026-11-29 (America/New_York) · 726 items screened_

## A. This week · 本周概览

The paper closest to your work this week merges aerial methane detections into a source-level inventory for 64 natural gas compressor stations and finds annual emissions 84% above the bottom-up estimate [B1]. Two satellite papers follow: a TROPOMI inversion for ten Southeast Asian countries that finds rice and livestock emissions well above UNFCCC reports [B2], and an operational machine-learning detector for public multispectral imagery whose alerts led to verified fixes at six persistent emitters [B3]. On methods, a deep-learning estimator lowers emission-rate error for aircraft plume imagery without wind data [B4]. Dates to keep: EGU27 abstracts are due 12 January [E1] and EDF Climate Corps applications close 20 December [F1].

本周与您研究最相关的论文将航测甲烷探测结果并入 64 座天然气压气站的源级排放清单，发现其年排放量比自下而上估算高 84% [B1]。其后是两篇卫星研究：一篇对东南亚十国开展 TROPOMI 反演，发现水稻和畜牧业排放远高于向 UNFCCC 提交的报告值 [B2]；另一篇介绍一种面向公开多光谱影像的业务化机器学习探测器，其预警促成六个持续排放源完成经核实的整改 [B3]。方法方面，一种深度学习估算器在不使用风场数据的情况下降低了航空羽流影像的排放速率估算误差 [B4]。需记下的日期：EGU27 摘要于 1 月 12 日截止 [E1]，EDF Climate Corps 申请于 12 月 20 日截止 [F1]。

- **Counts:** 8 papers (plus 1 title only) · 2 from other journals and preprints · 1 conference item · 1 opportunity
- **数量:** 8 篇论文（另有 1 篇仅列标题）· 2 篇来自其他期刊与预印本 · 1 条会议信息 · 1 项机会

## B. New papers: Key journals · 新论文：重点期刊

### [B1] Reconciliation through Integration: A Source-Level Bayesian Framework for Developing Measurement-Integrated Methane Inventories
- **Source:** Environmental Science & Technology · Article type not stated · Published online 2026-11-23 · <https://doi.org/10.1021/acs.est.6c14604>
- **Summary:** The authors treat bottom-up inventories and top-down aerial measurements at midstream natural gas facilities as complementary evidence. A source-level Bayesian framework builds bottom-up priors for each source category, updates them with attributed aerial detections and propagates them to annual estimates by Monte Carlo simulation. Across 64 compressor stations, the measurement-integrated annual estimates were 84% higher than the bottom-up inventory; compressor vents (rod packing and seal vents) and leakage through blowdown and isolation valves accounted for 90% of the asset-level revision. (Summary from the indexed abstract.)
- **Relevance:** High — turns aerial snapshots into annual, inventory-comparable estimates, the comparison at the center of your work.
- **标题:** 以整合实现调和：用于构建融合实测数据的甲烷排放清单的源级贝叶斯框架
- **摘要:** 作者将中游天然气设施的自下而上排放清单与自上而下的航测结果视为互补证据。该源级贝叶斯框架为每个排放源类别构建自下而上的先验分布，用已归因的航测探测结果加以更新，并通过蒙特卡洛模拟推算年度估算值。在 64 座压气站中，融合实测的年度估算比自下而上清单高 84%；压缩机放空（活塞杆填料放空和密封放空）以及经放空阀和隔离阀的泄漏占资产层面修正量的 90%。（摘要依据索引摘要撰写。）
- **相关性:** 高——把航测快照转化为可与清单比较的年度估算，这正是您研究的核心比较。

### [B2] Satellite Quantification of Methane Emissions from Individual Countries in Southeast Asia: Roles of Dry and Wet Seasons
- **Source:** ACS ES&T Air · Article type not stated · Published online 2026-11-26 · <https://doi.org/10.1021/acsestair.6c00300>
- **Summary:** TROPOMI observations and analytical inversions at up to 0.25° × 0.3125° resolution were run separately for the dry (October 2021–April 2022) and wet (May–September 2022) seasons over ten countries. The best estimate of annual total emissions is 47.9 (44.5–51.4) Tg a⁻¹, of which 27.8 Tg a⁻¹ is anthropogenic; anthropogenic emissions rise from 24.2 Tg a⁻¹ in the dry season to 32.8 Tg a⁻¹ in the wet season, largely from rice, livestock and previously overlooked oil and waste emissions. Rice and livestock emissions exceed UNFCCC reports by 64% and 53%.
- **Relevance:** High — a national-scale satellite inversion checked against UNFCCC reporting, the same inversion-versus-inventory logic you use, though oil and gas is a small share here.
- **标题:** 东南亚各国甲烷排放的卫星定量：旱季与雨季的作用
- **摘要:** 研究利用 TROPOMI 观测和分辨率最高达 0.25° × 0.3125° 的解析反演，对十个国家分别就旱季（2021 年 10 月–2022 年 4 月）和雨季（2022 年 5–9 月）进行估算。年总排放量的最佳估计为 47.9（44.5–51.4）Tg a⁻¹，其中人为排放为 27.8 Tg a⁻¹；人为排放从旱季的 24.2 Tg a⁻¹ 升至雨季的 32.8 Tg a⁻¹，增量主要来自水稻、畜牧业以及此前被忽视的石油和废弃物排放。水稻和畜牧业排放分别比 UNFCCC 报告值高 64% 和 53%。
- **相关性:** 高——国家尺度的卫星反演并与 UNFCCC 报告对照，与您所用的反演对比清单的思路相同，不过油气在该研究中只占很小份额。

### [B3] Artificial Intelligence for Methane Detection: From Continuous Monitoring to Verified Mitigation
- **Source:** Environmental Science & Technology · Article type not stated · Published online 2026-11-25 · <https://doi.org/10.1021/acs.est.6c06060>
- **Summary:** MARS-S2L is a machine-learning model that detects methane emissions in publicly available multispectral satellite imagery, trained on a curated set of over 80,000 images. It provides detections every 2 days and identified 78% of plumes with an 8% false-positive rate at 697 previously unseen sites. Run operationally, it has issued 2,776 notifications in 25 countries and led to verified mitigation of six persistent emitters, including a superemitter in Algeria that had released about 27,500 tonnes of methane a year for at least a decade.
- **Relevance:** High — super-emitter detection at scale, followed through to verified mitigation.
- **标题:** 人工智能用于甲烷探测：从连续监测到经核实的减排
- **摘要:** MARS-S2L 是一种在公开多光谱卫星影像中探测甲烷排放的机器学习模型，在经整理的逾 80,000 幅影像数据集上训练。它每 2 天提供一次探测结果，在 697 个此前未见过的站点识别出 78% 的羽流，误报率为 8%。业务化运行以来，它已在 25 个国家发出 2,776 条通知，并促成六个持续排放源经核实的减排，其中包括阿尔及利亚一个至少十年来每年排放约 27,500 吨甲烷的超级排放源。
- **相关性:** 高——大规模探测超级排放源，并一路追踪到经核实的减排。

### [B4] A deep learning-driven emission estimator utilizing a mixture of experts for local wind speed situations applied to high-resolution methane imagery
- **Source:** Atmospheric Measurement Techniques · Research article · Published online 2026-11-25 · <https://doi.org/10.5194/amt-19-7815-2026>
- **Summary:** A convolutional neural network with a mixture-of-experts architecture estimates point-source emission rates from methane imagery without auxiliary wind speed, trained on large-eddy-simulation plumes embedded in AVIRIS-NG background scenes. Without external wind information it reaches a mean absolute percentage error of 5.65% for scenes with emission rates above 100 kg h⁻¹, a 40% improvement over earlier implementations, and is almost unbiased across emission rates and wind speeds. Results are on synthetic scenes.
- **Relevance:** High — emission-rate quantification for aircraft plume imagery, where wind uncertainty usually dominates.
- **标题:** 针对局地风速情境、采用混合专家结构的深度学习排放估算器及其在高分辨率甲烷影像中的应用
- **摘要:** 一种采用混合专家（mixture-of-experts）架构的卷积神经网络无需辅助风速数据即可从甲烷影像估算点源排放速率，其训练数据为嵌入 AVIRIS-NG 背景场景的大涡模拟羽流。在不使用外部风场信息的情况下，该网络对排放速率高于 100 kg h⁻¹ 的场景达到 5.65% 的平均绝对百分比误差，较以往实现改进 40%，且在不同排放速率和风速下几乎无偏。结果基于合成场景。
- **相关性:** 高——针对航空羽流影像的排放速率定量，而此类定量中风速不确定性通常占主导。

### [B5] Linking Methane Emission Reductions To Design and Operational Changes at a US Landfill
- **Source:** ACS ES&T Air · Article type not stated · Published online 2026-11-24 · <https://doi.org/10.1021/acsestair.6c00226>
- **Summary:** Airborne and satellite remote sensing tracked methane point-source emissions at a municipal solid waste landfill in Monterey, California, while its gas collection system and work face changed. Spatial information in the observations was used to attribute emissions, showing that well installation and intermediate cover at new waste areas reduced emissions over short time scales.
- **Relevance:** Medium — the same point-source imaging and attribution approach used to verify mitigation, applied to waste rather than oil and gas.
- **标题:** 将美国一座垃圾填埋场的甲烷减排与其设计和运行变更相关联
- **摘要:** 研究利用机载和卫星遥感，在加利福尼亚州蒙特雷一座城市固体废物填埋场的集气系统和作业面发生变化期间追踪其甲烷点源排放。利用观测中的空间信息对排放进行归因，结果表明，在新填埋区安装集气井和铺设中间覆盖层可在短时间尺度内减少排放。
- **相关性:** 中——同样以点源成像与归因方法核验减排，但对象是废弃物而非油气。

### [B6] Radiative Constraints on VIIRS Nighttime Detectability of Lower-Tropospheric Methane
- **Source:** Atmospheric Measurement Techniques · Research article · Published online 2026-11-23 · <https://doi.org/10.5194/amt-19-7667-2026>
- **Summary:** A MODTRAN6 sensitivity study tests whether the VIIRS M12 channel (3.7 µm) can detect nighttime methane plumes in the lower troposphere. Plumes confined to the shallow nocturnal boundary layer give a negligible signal; at native pixel scale, detection (SNR ≥ 2) is probable only for an extreme scenario at 9× the baseline concentration, and surface emissivity uncertainty (0.185 K) exceeds instrument noise and sets the detection floor.
- **Relevance:** Medium — defines the limits of nighttime emitter detection with an operational sensor.
- **标题:** VIIRS 夜间探测对流层低层甲烷能力的辐射约束
- **摘要:** 一项基于 MODTRAN6 的敏感性研究检验了 VIIRS M12 通道（3.7 µm）能否探测对流层低层的夜间甲烷羽流。局限于浅薄夜间边界层内的羽流信号可忽略不计；在原始像元尺度上，只有在浓度为基线 9× 的极端情景下才可能实现探测（SNR ≥ 2），而地表发射率不确定性（0.185 K）超过仪器噪声，决定了探测下限。
- **相关性:** 中——界定了用业务化传感器探测夜间排放源的能力极限。

## C. New papers: Field journals · 新论文：领域期刊

### [C1] Isotope evidence for changing methane sources at high northern latitudes
- **Source:** Proceedings of the National Academy of Sciences · Article type not stated · Published online 2026-11-23 · <https://doi.org/10.1073/pnas.2532176123>
- **Summary:** Isotope source signatures derived from high- and mid-northern-latitude observations shifted after 2007 by −3.6 to −5.1‰ at high northern latitudes and by −0.4 to −0.9‰ at mid-northern latitudes, which the authors find was likely caused by a shift from thermogenic and pyrogenic to microbial sources. They suggest current inverse models may underestimate the shift between fossil and microbial emissions at high northern latitudes.
- **Relevance:** Medium — an isotopic constraint on the fossil share of methane that inversions and inventories need to match.
- **标题:** 北半球高纬度地区甲烷来源变化的同位素证据
- **摘要:** 由北半球高纬度和中纬度观测推导的同位素源特征值在 2007 年后发生偏移：高纬度地区偏移 −3.6 至 −5.1‰，中纬度地区偏移 −0.4 至 −0.9‰；作者认为这很可能源于热成因和燃烧成因来源向微生物来源的转变。他们指出，现有反演模型可能低估了北半球高纬度地区化石排放与微生物排放之间的转变。
- **相关性:** 中——对甲烷中化石来源的占比给出同位素约束，反演和排放清单都需与之相符。

### [C2] Temperature-dependent kinetic isotope effects in methane reactions with OH and Cl reshape atmospheric sink fractionation
- **Source:** Proceedings of the National Academy of Sciences · Article type not stated · Published online 2026-11-25 · <https://doi.org/10.1073/pnas.2520978123>
- **Summary:** First-principles calculations give temperature-dependent kinetic isotope effects for methane isotopologues reacting with OH and Cl over 100 to 500 K. In the EMAC chemistry–climate model they produce systematically different sink fractionation factors than temperature-invariant values, with the largest differences for chlorine oxidation in the cold upper troposphere and stratosphere.
- **Relevance:** Medium — changes the sink correction used when isotopes separate fossil from biological methane.
- **标题:** 甲烷与 OH 和 Cl 反应中依赖温度的动力学同位素效应重塑大气汇分馏
- **摘要:** 第一性原理计算给出了甲烷同位素体在 100 至 500 K 范围内与 OH 和 Cl 反应时依赖温度的动力学同位素效应。将其引入 EMAC 化学–气候模式后，所得汇分馏系数与采用不随温度变化的数值时存在系统性差异，其中寒冷的对流层上层和平流层中氯氧化的差异最大。
- **相关性:** 中——改变了利用同位素区分化石甲烷与生物甲烷时所用的汇校正。

**Also noted (title only):**
- [Seasonal Variations in Methane Mole Fraction and Stable Isotope Ratios in Debrecen, Hungary: Characterizing Urban Emissions](https://doi.org/10.1016/j.atmosenv.2026.122522) · Atmospheric Environment · Online 2026-11-28

## D. Other journals and preprints · 其他期刊与预印本

### [D1] GEOS-Chem-hyd: enabling source-oriented sensitivity analysis with GEOS-Chem
- **Source:** Geoscientific Model Development · Model description paper · Published online 2026-11-25 · <https://doi.org/10.5194/gmd-19-11243-2026>
- **Summary:** Hyperdual-number sensitivity analysis is built into GEOS-Chem, computing first- and second-order sensitivities of concentrations to emissions simultaneously and avoiding finite-difference errors; results agree with GEOS-Chem version 14.0.0-rc.3 within expected error. The demonstration covers nitrogen oxide effects on ozone and aerosols, at about four times the computational cost of a standard GEOS-Chem run.
- **Relevance:** Medium — exact emission sensitivities in the model behind many methane inversions, although shown here for air quality, not methane.
- **标题:** GEOS-Chem-hyd：在 GEOS-Chem 中实现面向排放源的敏感性分析
- **摘要:** 该研究将基于超对偶数（hyperdual number）的敏感性分析集成到 GEOS-Chem 中，可同时计算浓度对排放的一阶和二阶敏感性，并避免有限差分误差；结果与 GEOS-Chem 14.0.0-rc.3 版本在预期误差范围内一致。示例分析了氮氧化物对臭氧和气溶胶的影响，计算成本约为标准 GEOS-Chem 运行的四倍。
- **相关性:** 中——在许多甲烷反演所依托的模式中提供精确的排放敏感性，不过本文展示的是空气质量应用而非甲烷。

### [D2] Operational data disclosure shapes satellite verification of power-plant CO2 emissions
- **Source:** Preprint (EarthArXiv) · Posted 2026-11-24 · <https://doi.org/10.31223/x5hf9z>
- **Summary:** Using US satellite benchmarks, US and European generation and emissions records, Sentinel-5P NO2 matchups and simulations across 11,543 stations, the authors ask when satellites reduce the error in annual emission changes at power plants. With routine US generation records, archived EMIT retrievals give no gain (−3.3%) and ground references beat satellites by 14 to 32 percentage points. Without hourly plant-load data, even idealized sensors detect a single plant's misreporting (at 80% statistical power) only when it exceeds 70%, compared with 6.3% when hourly load is available. Not yet peer reviewed.
- **Relevance:** Medium — a test of when satellite plume imaging adds value over reported data, for CO2 rather than methane.
- **标题:** 运行数据公开程度影响卫星对电厂 CO2 排放的核查
- **摘要:** 作者综合美国卫星基准、美国和欧洲的发电与排放记录、Sentinel-5P NO2 匹配数据以及覆盖 11,543 座电站的模拟，探讨卫星在什么条件下能降低电厂年度排放变化的误差。在具备美国常规发电记录时，存档的 EMIT 反演结果没有带来增益（−3.3%），地面参考数据比卫星好 14 至 32 个百分点。若缺少逐时电厂负荷数据，即使理想化传感器也只有在单个电厂错报幅度超过 70% 时才能检出（统计功效 80%），而有逐时负荷数据时这一阈值为 6.3%。尚未经同行评审。
- **相关性:** 中——检验了卫星羽流成像何时能在报告数据之外提供附加价值，对象是 CO2 而非甲烷。

## E. Conferences · 学术会议

### [E1] EGU General Assembly 2027: abstract deadline
- **Event:** EGU General Assembly 2027 (EGU27) · 4–9 April 2027 · Austria Center Vienna, Vienna, Austria, and online
- **What:** Call for abstracts open since 2 November 2026; abstracts due 12 January 2027, 13:00 CET
- **Key date:** 2027-01-12 (Reminder)
- **Link:** <https://www.egu27.eu/>
- **Summary:** The European Geosciences Union's annual meeting in Vienna is taking abstracts until 12 January 2027.
- **Note:** The page asks for financial support applications by 1 December, which is today.
- **摘要:** 欧洲地球科学联合会（EGU）在维也纳举行的年会正在征集摘要，截止日期为 2027 年 1 月 12 日。
- **备注:** 页面要求在 12 月 1 日（即今天）之前提交参会资助申请。

## F. Opportunities · 学术机会

### [F1] Climate Corps® US Fellows
- **Kind:** Fellowship
- **Who:** Environmental Defense Fund · host organizations across the United States (remote, hybrid or on site) · 10 to 12 weeks between June and September, plus a virtual Foundations Week in late May
- **Who can apply:** Graduate degree and certificate students who are eligible to work in the United States during the summer
- **Deadline:** 2026-12-20, 11:59pm PT (Reminder)
- **Link:** <https://business.edf.org/climate-corps/fellows/us/>
- **Summary:** A paid summer fellowship (hosts pay at least $1,400 per week, plus $1,400 for Foundations Week) on climate and energy projects such as greenhouse gas accounting and net-zero roadmaps; candidates state preferences from the list of 2027 host projects.
- **摘要:** 带薪暑期研修项目（接收机构每周支付至少 $1,400，另付 Foundations Week 的 $1,400），内容为温室气体核算、净零路线图等气候与能源项目；申请人从 2027 年接收机构项目清单中填报意向。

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
