#!/usr/bin/env python3
"""Seed script to populate verification status for existing documents."""

import asyncio
from datetime import datetime
from sqlalchemy import update

from backend.database.session import SessionLocal
from backend.database.models.document import Document, VerificationStatus, FullTextStatus


# Bare Acts that are verified from official sources
BARE_ACTS = [
    {"id": "constitution_india", "title": "Constitution of India", "verification": "verified_official", "full_text": "complete"},
    {"id": "bnss_2023", "title": "Bharatiya Nagarik Suraksha Sanhita, 2023", "verification": "verified_official", "full_text": "complete"},
    {"id": "bns_2023", "title": "Bharatiya Nyaya Sanhita, 2023", "verification": "verified_official", "full_text": "complete"},
    {"id": "bsa_2023", "title": "Bharatiya Sakshya Adhiniyam, 2023", "verification": "verified_official", "full_text": "complete"},
    {"id": "cpc_1908", "title": "Code of Civil Procedure, 1908", "verification": "verified_official", "full_text": "complete"},
    {"id": "contract_1872", "title": "Indian Contract Act, 1872", "verification": "verified_official", "full_text": "complete"},
    {"id": "companies_2013", "title": "Companies Act, 2013", "verification": "verified_official", "full_text": "complete"},
    {"id": "it_act_2000", "title": "Information Technology Act, 2000", "verification": "verified_official", "full_text": "complete"},
    {"id": "arb_act_1996", "title": "Arbitration and Conciliation Act, 1996", "verification": "verified_official", "full_text": "complete"},
    {"id": "ibc_2016", "title": "Insolvency and Bankruptcy Code, 2016", "verification": "verified_official", "full_text": "complete"},
    {"id": "ni_act_1881", "title": "Negotiable Instruments Act, 1881", "verification": "verified_official", "full_text": "complete"},
    {"id": "hma_1955", "title": "Hindu Marriage Act, 1955", "verification": "verified_official", "full_text": "complete"},
    {"id": "sma_1954", "title": "Special Marriage Act, 1954", "verification": "verified_official", "full_text": "complete"},
    {"id": "dv_act_2005", "title": "Protection of Women from Domestic Violence Act, 2005", "verification": "verified_official", "full_text": "complete"},
    {"id": "jj_act_2015", "title": "Juvenile Justice Act, 2015", "verification": "verified_official", "full_text": "complete"},
    {"id": "pocso_2012", "title": "POCSO Act, 2012", "verification": "verified_official", "full_text": "complete"},
    {"id": "pmla_2002", "title": "Prevention of Money Laundering Act, 2002", "verification": "verified_official", "full_text": "complete"},
    {"id": "competition_2002", "title": "Competition Act, 2002", "verification": "verified_official", "full_text": "complete"},
    {"id": "copyright_1957", "title": "Copyright Act, 1957", "verification": "verified_official", "full_text": "complete"},
    {"id": "trademarks_1999", "title": "Trade Marks Act, 1999", "verification": "verified_official", "full_text": "complete"},
    {"id": "patents_1970", "title": "Patents Act, 1970", "verification": "verified_official", "full_text": "complete"},
    {"id": "tpa_1882", "title": "Transfer of Property Act, 1882", "verification": "verified_official", "full_text": "complete"},
    {"id": "sra_1963", "title": "Specific Relief Act, 1963", "verification": "verified_official", "full_text": "complete"},
    {"id": "limitation_1963", "title": "Limitation Act, 1963", "verification": "verified_official", "full_text": "complete"},
    {"id": "consumer_2019", "title": "Consumer Protection Act, 2019", "verification": "verified_official", "full_text": "complete"},
    {"id": "rti_2005", "title": "Right to Information Act, 2005", "verification": "verified_official", "full_text": "complete"},
    {"id": "epa_1986", "title": "Environment Protection Act, 1986", "verification": "verified_official", "full_text": "complete"},
    {"id": "mva_1988", "title": "Motor Vehicles Act, 1988", "verification": "verified_official", "full_text": "complete"},
]

# Supreme Court Landmark Judgments
SC_JUDGMENTS = [
    {"id": "sc-2022-satender-kumar-antil", "title": "Satender Kumar Antil v. CBI", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-2014-arnesh-kumar", "title": "Arnesh Kumar v. State of Bihar", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-2013-lalita-kumari", "title": "Lalita Kumari v. Govt of UP", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-2017-puttaswamy", "title": "KS Puttaswamy v. Union of India", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-1973-kesavananda", "title": "Kesavananda Bharati v. State of Kerala", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-1978-maneka-gandhi", "title": "Maneka Gandhi v. Union of India", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-1990-bhajan-lal", "title": "State of Haryana v. Bhajan Lal", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-1996-dk-basu", "title": "DK Basu v. State of West Bengal", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-1984-sharad-birdhichand", "title": "Sharad Birdhichand Sarda v. State of Maharashtra", "verification": "verified_official", "full_text": "complete"},
    {"id": "sc-2024-goolrukh", "title": "Goolrukh Gupta v. Burjor Pardiwala", "verification": "verified_official", "full_text": "complete"},
]


async def seed_verification_status():
    async with SessionLocal() as session:
        # Update Bare Acts
        for act in BARE_ACTS:
            await session.execute(
                update(Document)
                .where(Document.id == act["id"])
                .values(
                    verification_status=act["verification"],
                    full_text_status=act["full_text"],
                    last_verified_at=datetime.utcnow(),
                )
            )
        
        # Update SC Judgments
        for judgment in SC_JUDGMENTS:
            await session.execute(
                update(Document)
                .where(Document.id == judgment["id"])
                .values(
                    verification_status=judgment["verification"],
                    full_text_status=judgment["full_text"],
                    last_verified_at=datetime.utcnow(),
                )
            )
        
        await session.commit()
        print(f"Updated {len(BARE_ACTS)} Bare Acts and {len(SC_JUDGMENTS)} SC Judgments")


if __name__ == "__main__":
    import asyncio
    from datetime import datetime
    from sqlalchemy import update
    from backend.database.session import SessionLocal
    from backend.database.models.document import Document
    asyncio.run(seed_verification_status())
