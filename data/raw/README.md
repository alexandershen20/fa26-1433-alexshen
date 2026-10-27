# Raw data

Store original, unmodified source data here. These files are ignored by Git by default. Document each source, access date, and any instructions needed to obtain the data.

## USAspending pilot
Source: https://www.spending.gov/

Pilot downloads FY2017-2025 data of PSCs 1305, 1310, and 1315

Download filter:
- Awarding agency from Depertment of Defense
- Prime contract award types A/B/C/D
- Transaction dates within fiscal year (Oct. 1 - Sept. 30)
- No obligation sign filter, positive, zero, and negative transactions retained

Run from repository root:

'''bash
.venv/bin/python code/download_usaspending.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding
'''

For each FY, the download saves:

'''text
data/raw/usaspending/fy[2017]_awarding_1305-1310-1315/
    download.zip
    request.json
'''

The ZIPs can contain both prime-transaction and subaward CSVs. The cleaning
script reads only prime-transaction CSVs. It uses `federal_action_obligation`,
not cumulative award obligations.

The analysis reads only the combined-PSC folders selected by its arguments.
Do not combine these with overlapping single-PSC downloads or separate
funding-agency extracts.

## Reuse and limitations

Downloader checks and resuses completed zips. Transfers that are interrupted will restart when the command is rerun.

USAspending records may be revised. Repeating a live download later may produce different data. Retian original zips seperately from git for exact replication.

## Other source material

1. UKRAINE-INFOGRAPHIC-15JAN2024, 10-06-2026, go to https://www.war.gov/News/Releases/Release/Article/3675738/infographic-ukraine-security-assistance-contract-actions-industrial-base-invest/ and access the first link

    - Infographic is background material and not used to assign pilot's exposure labels.
