# LULC Carbon Stock Estimator (QGIS Plugin)

A flexible QGIS 3 plugin for estimating **Above-Ground Biomass (AGB)**, **Above-Ground Carbon (AGC)**, optional **Below-Ground Carbon (BGC)**, and **$\text{CO}_2$ equivalent** stocks across landscapes using **Land Use/Land Cover (LULC)** data in either **Raster** (`.tif`) or **Vector** (`.shp` / `.gpkg`) format.

The methodology and default carbon emission/stock factors follow **SNI 7645:2010** (*Klasifikasi Penutup Lahan*), **Tosiani (2015)**, and the Indonesian Competency Standard Module **KHT.IK02.053.01** (*Menghitung Cadangan Karbon*).

---

## Key Features

- **Dual Spatial Input Support:**
  - **Raster Mode:** Scans integer/classified GeoTIFF rasters (e.g., Google Earth Engine, SCP, or Random Forest outputs) in memory-safe blocks, computes class areas in hectares, and optionally exports spatial carbon density rasters (`ton C/ha`).
  - **Vector Mode:** Scans polygon layers (`.shp`, `.gpkg`), computes accurate ellipsoidal/planar areas (`AREA_HA`), and exports enriched spatial layers with `LULC_CODE`, `LULC_ACR`, `LULC_NAME`, `AREA_HA`, `MEAN_AGB`, `MEAN_AGC`, `AGB_TON`, `AGC_TON`, `BGC_TON`, `TOT_C_TON`, and `CO2E_TON` attributes.
- **Universal Code & Numeric ID Auto-Matching:**
  - Supports **Universal Numeric IDs (`1–23`)**, **SNI/KLHK Acronyms** (`HP`, `HS`, `HMP`, etc.), **KLHK 4/5-digit numeric codes** (`2001`, `2002`, `20041`, etc.), and class names.
- **Flexible Interactive Table:**
  - Click **Scan Kelas dari Layer** to detect unique classes automatically, edit Mean AGB/AGC values directly inside the GUI, toggle automatic `Mean AGC = Mean AGB × CF` (default `0.47`), add manual classes, or import/export custom CSV/JSON lookup tables.
- **Comprehensive Reporting:**
  - Calculates total area ($\text{ha}$), total AGB ($\text{ton}$), total AGC ($\text{ton C}$), optional BGC ($\text{ton C}$), total carbon ($\text{ton C}$), and $\text{CO}_2$ equivalent ($\text{ton CO}_2\text{e} = \text{Total Carbon} \times \frac{44}{12}$), exportable to CSV and Excel (`.xlsx`).

---

## Methodology

Following **Tosiani (2015)** and **Modul KHT.IK02.053.01**:

$$\text{Total Carbon Stock (ton C)} = \sum_{i=1}^{n} \left( A_i \times B_i \right)$$

Where:
- $A_i$ = Mean Above-Ground Carbon factor for land cover class $i$ ($\text{ton C/ha}$), derived from $\text{Mean AGB}_i \times 0.47$.
- $B_i$ = Area of land cover class $i$ ($\text{ha}$).

---

## Universal LULC Reference Codes (23 Classes)

Use the **Universal ID (`1–23`)**, **SNI/KLHK Acronym**, or **KLHK Code** when preparing classified rasters or vector attributes so the plugin automatically maps each class to its corresponding carbon factor:

| Universal ID | SNI/KLHK Acronym | KLHK Code | Land Cover Class | Mean AGB (ton/ha) | Mean AGC (ton/ha) |
| :---: | :---: | :---: | :--- | :---: | :---: |
| **1** | `HP` | `2001` | Hutan Lahan Kering Primer (Primary Dryland Forest) | 269.4 | 126.618 |
| **2** | `HS` | `2002` | Hutan Lahan Kering Sekunder (Secondary Dryland Forest) | 203.3 | 95.551 |
| **3** | `HMP` | `2004` | Hutan Mangrove Primer (Primary Mangrove Forest) | 263.9 | 124.033 |
| **4** | `HMS` | `20041` | Hutan Mangrove Sekunder (Secondary Mangrove Forest) | 201.7 | 94.799 |
| **5** | `HRP` | `2005` | Hutan Rawa Primer (Primary Swamp Forest) | 274.8 | 129.156 |
| **6** | `HRS` | `20051` | Hutan Rawa Sekunder (Secondary Swamp Forest) | 170.5 | 80.135 |
| **7** | `HT` | `2006` | Hutan Tanaman (Plantation Forest) | 64.0 | 30.080 |
| **8** | `PK` | `2010` | Perkebunan (Estate Crop / Plantation) | 63.0 | 29.610 |
| **9** | `B` | `2007` | Semak Belukar (Shrubland) | 30.0 | 14.100 |
| **10** | `BR` | `20071` | Semak Belukar Rawa (Swamp Shrubland) | 30.0 | 14.100 |
| **11** | `PC` | `20092` | Pertanian Lahan Kering Campur (Mixed Dryland Agriculture) | 30.0 | 14.100 |
| **12** | `PT` | `20091` | Pertanian Lahan Kering (Pure Dryland Agriculture) | 10.0 | 4.700 |
| **13** | `TR` | `20122` | Transmigrasi (Transmigration Area) | 10.0 | 4.700 |
| **14** | `PM` | `2012` | Pemukiman (Settlement) | 5.0 | 2.350 |
| **15** | `S` | `3000` | Savanna / Padang Rumput (Savanna / Grassland) | 4.5 | 2.115 |
| **16** | `T` | `2014` | Tanah Terbuka (Bare Land / Open Soil) | 2.5 | 1.175 |
| **17** | `SW` | `20093` | Sawah (Paddy Field) | 2.0 | 0.940 |
| **18** | `TM` | `20094` | Tambak (Fishpond / Aquaculture) | 0.0 | 0.000 |
| **19** | `A` | `5001` | Badan Air (Water Body) | 0.0 | 0.000 |
| **20** | `RW` | `50011` | Rawa (Swamp / Wetland) | 0.0 | 0.000 |
| **21** | `BDR` | `20121` | Bandara / Pelabuhan (Airport / Harbor) | 0.0 | 0.000 |
| **22** | `PB` | `20141` | Pertambangan (Mining Area) | 0.0 | 0.000 |
| **23** | `AW` | `2500` | Awan (Cloud Cover) | 0.0 | 0.000 |

---

## Installation

1. **Direct Folder Copy:** Copy the `lulc_carbon_estimator` folder into your QGIS plugins directory:
   - **Windows:** `C:\Users\<USER>\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins\`
   - **Linux:** `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/`
   - **macOS:** `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/`
2. **Or Install via ZIP:** Open **Plugins → Manage and Install Plugins... → Install from ZIP**, select `lulc_carbon_estimator.zip`, and click **Install Plugin**.
3. Enable **LULC Carbon Stock Estimator** in the **Installed** tab.

---

## Author & License

- **Author:** Muhammad Parif (`payip28muhammad@apps.ipb.ac.id`)
- **License:** GNU General Public License v2.0 or later (GPL-2.0+)
