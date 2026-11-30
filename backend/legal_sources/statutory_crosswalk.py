"""Indian Statutory Crosswalk Engine.

Maps between historical statutes (IPC, CrPC, Evidence Act)
and 2023 enacted statutes (BNS, BNSS, BSA), along with
the Constitution of India and Personal/Family Law / UCC provisions.
"""

from dataclasses import dataclass
from enum import Enum
import re


class StatutoryEra(str, Enum):
    OLD_HISTORIC = "OLD_HISTORIC"  # IPC, CrPC 1973, IEA 1872
    NEW_2023 = "NEW_2023"          # BNS 2023, BNSS 2023, BSA 2023


@dataclass
class ProvisionMapping:
    source_statute: str
    source_section: str
    target_statute: str
    target_section: str
    offense_title: str
    hindi_title: str
    category: str
    key_ingredients: list[str]


@dataclass
class ConstitutionArticle:
    article: str
    title: str
    hindi_title: str
    part_or_category: str
    summary: str


@dataclass
class ArbitrationSection:
    statute: str
    section: str
    title: str
    subsections: dict[str, str]
    key_ingredients: list[str]


@dataclass
class RERASection:
    statute: str
    section: str
    title: str
    subsections: dict[str, str]
    key_ingredients: list[str]


@dataclass
class RFCTLARRSection:
    statute: str
    section: str
    title: str
    subsections: dict[str, str]
    key_ingredients: list[str]
    repealed_statute: str = "Land Acquisition Act, 1894"
    repealed_section: str = "18"
    equivalence_degree: str = "modified"


# Core penal crosswalk
_IPC_BNS_TABLE: list[ProvisionMapping] = [
    ProvisionMapping(
        source_statute="IPC",
        source_section="302",
        target_statute="BNS",
        target_section="103(1)",
        offense_title="Murder (Punishment for murder)",
        hindi_title="हत्या के लिए दंड",
        category="Offenses Affecting Life",
        key_ingredients=["Intention of causing death", "Knowledge that act is likely to cause death", "Bodily injury sufficient in ordinary course of nature to cause death"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="307",
        target_statute="BNS",
        target_section="109",
        offense_title="Attempt to Murder",
        hindi_title="हत्या का प्रयास",
        category="Offenses Affecting Life",
        key_ingredients=["Act done with intention or knowledge", "Execution under circumstances where death would constitute murder"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="420",
        target_statute="BNS",
        target_section="318(4)",
        offense_title="Cheating and dishonestly inducing delivery of property",
        hindi_title="धोखाधड़ी और बेईमानी से संपत्ति परिदान कराना",
        category="Offenses Against Property",
        key_ingredients=["Deception of any person", "Fraudulent or dishonest inducement", "Delivery of any property"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="376",
        target_statute="BNS",
        target_section="64",
        offense_title="Rape (Punishment for rape)",
        hindi_title="बलात्कार के लिए दंड",
        category="Offenses Against Women",
        key_ingredients=["Sexual intercourse against will or without consent"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="498A",
        target_statute="BNS",
        target_section="85",
        offense_title="Husband or relative of husband subjecting woman to cruelty",
        hindi_title="पति या पति के नातेदार द्वारा महिला के प्रति क्रूरता",
        category="Offenses Against Marriage",
        key_ingredients=["Willful conduct likely to drive woman to suicide or cause grave injury", "Harassment for unlawful dowry demand"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="379",
        target_statute="BNS",
        target_section="303(2)",
        offense_title="Theft (Punishment for theft)",
        hindi_title="चोरी के लिए दंड",
        category="Offenses Against Property",
        key_ingredients=["Dishonest taking of movable property out of possession without consent"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="34",
        target_statute="BNS",
        target_section="3(5)",
        offense_title="Acts done by several persons in furtherance of common intention",
        hindi_title="सामान्य आशय को अग्रसर करने में कई व्यक्तियों द्वारा किए गए कार्य",
        category="General Explanations",
        key_ingredients=["Criminal act done by several persons", "Common intention of all", "Participation in action"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="120B",
        target_statute="BNS",
        target_section="61",
        offense_title="Criminal Conspiracy",
        hindi_title="आपराधिक षड्यंत्र",
        category="Inchoate Offenses",
        key_ingredients=["Agreement between two or more persons", "To do or cause to be done an illegal act"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="124A",
        target_statute="BNS",
        target_section="152",
        offense_title="Act endangering sovereignty, unity and integrity of India (Successor to Sedition)",
        hindi_title="भारत की संप्रभुता, एकता और अखंडता को खतरे में डालने वाले कृत्य",
        category="Offenses Against the State",
        key_ingredients=["Exciting or attempting to excite secession, armed rebellion, or subversive activities"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="506",
        target_statute="BNS",
        target_section="351",
        offense_title="Criminal Intimidation",
        hindi_title="आपराधिक धमकी",
        category="Criminal Intimidation",
        key_ingredients=["Threat to person, reputation, or property with intent to cause alarm"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="304A",
        target_statute="BNS",
        target_section="106(1)",
        offense_title="Causing death by negligence",
        hindi_title="उपेक्षा द्वारा मृत्यु कारित करना",
        category="Offenses Affecting Life",
        key_ingredients=["Rash or negligent act not amounting to culpable homicide", "Direct proximate cause of death"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="323",
        target_statute="BNS",
        target_section="115(2)",
        offense_title="Voluntarily causing hurt",
        hindi_title="स्वेच्छापूर्वक उपहति कारित करना",
        category="Offenses Affecting Human Body",
        key_ingredients=["Bodily pain, disease or infirmity caused voluntarily"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="354",
        target_statute="BNS",
        target_section="74",
        offense_title="Assault or criminal force to woman with intent to outrage her modesty",
        hindi_title="स्त्री की लज्जा भंग करने के आशय से उस पर हमला या आपराधिक बल का प्रयोग",
        category="Offenses Against Women",
        key_ingredients=["Assault or criminal force to a woman", "Intent or knowledge that modesty will be outraged"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="406",
        target_statute="BNS",
        target_section="316(2)",
        offense_title="Criminal breach of trust",
        hindi_title="आपराधिक न्यासभंग के लिए दंड",
        category="Offenses Against Property",
        key_ingredients=["Entrustment of property", "Dishonest misappropriation or conversion to own use"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="468",
        target_statute="BNS",
        target_section="336(3)",
        offense_title="Forgery for purpose of cheating",
        hindi_title="छल के प्रयोजन से कूटरचना",
        category="Offenses Relating to Documents",
        key_ingredients=["Making false document", "Forged with intent to cheat"],
    ),
    ProvisionMapping(
        source_statute="IPC",
        source_section="471",
        target_statute="BNS",
        target_section="340(2)",
        offense_title="Using as genuine a forged document",
        hindi_title="कूटरचित दस्तावेज का असली के रूप में उपयोग",
        category="Offenses Relating to Documents",
        key_ingredients=["Fraudulently or dishonestly using document as genuine", "Knowing or having reason to believe it is forged"],
    ),
]

# Procedural criminal crosswalk (CrPC <-> BNSS)
_CRPC_BNSS_TABLE: list[ProvisionMapping] = [
    ProvisionMapping(
        source_statute="CrPC",
        source_section="154",
        target_statute="BNSS",
        target_section="173",
        offense_title="Information in cognizable cases (First Information Report - FIR)",
        hindi_title="संज्ञेय मामलों में सूचना (प्रथम सूचना रिपोर्ट / प्राथमिकी)",
        category="Investigation Procedure",
        key_ingredients=["Information relating to cognizable offense", "Reduced to writing", "Signed by informant", "E-FIR provisions under BNSS"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="41A",
        target_statute="BNSS",
        target_section="35(3)",
        offense_title="Notice of appearance before police officer",
        hindi_title="पुलिस अधिकारी के समक्ष उपस्थिति की सूचना",
        category="Arrest Procedure",
        key_ingredients=["Offense punishable with less than 7 years imprisonment", "Notice issued prior to arrest unless recorded reasons exist"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="161",
        target_statute="BNSS",
        target_section="180",
        offense_title="Examination of witnesses by police",
        hindi_title="पुलिस द्वारा गवाहों की परीक्षा",
        category="Investigation Procedure",
        key_ingredients=["Oral examination of persons acquainted with facts", "Audio-video electronic recording permitted under BNSS"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="167",
        target_statute="BNSS",
        target_section="187",
        offense_title="Procedure when investigation cannot be completed in 24 hours (Police Custody & Default Bail)",
        hindi_title="रिमांड एवं डिफॉल्ट जमानत प्रक्रिया",
        category="Custody and Remand",
        key_ingredients=["Magistrate authorization of detention", "15 days police custody in whole or parts during initial 40/60 days", "Statutory default bail at 60/90 days"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="173",
        target_statute="BNSS",
        target_section="193",
        offense_title="Report of police officer on completion of investigation (Charge Sheet)",
        hindi_title="अन्वेषण समाप्त होने पर पुलिस अधिकारी की रिपोर्ट (आरोप पत्र)",
        category="Trial Procedure",
        key_ingredients=["Submission of police final report within statutory period", "Supply of documents to accused in electronic format permitted"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="437",
        target_statute="BNSS",
        target_section="480",
        offense_title="When bail may be taken in case of non-bailable offense (Regular Bail before Magistrate)",
        hindi_title="गैर-जमानती अपराधों में जमानत",
        category="Bail Provisions",
        key_ingredients=["Discretion to grant bail in non-capital offenses", "Special protections for women, minors, and sick/infirm persons"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="438",
        target_statute="BNSS",
        target_section="482",
        offense_title="Direction for grant of bail to person apprehending arrest (Anticipatory Bail)",
        hindi_title="गिरफ्तारी की आशंका वाले व्यक्ति को जमानत का निर्देश (अग्रिम जमानत)",
        category="Bail Provisions",
        key_ingredients=["Reasonable apprehension of arrest in non-bailable offense", "High Court or Court of Session jurisdiction", "Conditions: joining investigation, non-tampering"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="439",
        target_statute="BNSS",
        target_section="483",
        offense_title="Special powers of High Court or Court of Session regarding bail",
        hindi_title="जमानत के संबंध में उच्च न्यायालय या सत्र न्यायालय की विशेष शक्तियां",
        category="Bail Provisions",
        key_ingredients=["Power to release accused on bail in custody", "Power to impose or modify conditions"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="482",
        target_statute="BNSS",
        target_section="528",
        offense_title="Saving of inherent powers of High Court (Quashing of FIR / Proceedings)",
        hindi_title="उच्च न्यायालय की अंतर्निहित शक्तियों की व्यावृत्ति (प्राथमिकी/कार्यवाही निरस्त करना)",
        category="Inherent Powers",
        key_ingredients=["To give effect to any order under Code", "To prevent abuse of process of any court", "To secure ends of justice"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="91",
        target_statute="BNSS",
        target_section="94",
        offense_title="Summons to produce document or other thing",
        hindi_title="दस्तावेज या अन्य चीज पेश करने के लिए समन",
        category="Investigation & Trial Procedure",
        key_ingredients=["Production necessary or desirable for investigation/trial", "Order by court or summons by officer in charge of police station"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="200",
        target_statute="BNSS",
        target_section="223",
        offense_title="Examination of complainant",
        hindi_title="परिवादी की परीक्षा",
        category="Complaints to Magistrates",
        key_ingredients=["Magistrate taking cognizance examines complainant and witnesses on oath", "Opportunity of hearing to accused before issue of process under BNSS"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="311",
        target_statute="BNSS",
        target_section="348",
        offense_title="Power to summon material witness, or examine person present",
        hindi_title="तात्विक साक्षी को समन करने या उपस्थित व्यक्ति की परीक्षा करने की शक्ति",
        category="Conduct of Proceedings",
        key_ingredients=["Court power at any stage to summon any person as witness", "Essential to the just decision of the case"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="389",
        target_statute="BNSS",
        target_section="430",
        offense_title="Suspension of sentence pending appeal; release of appellant on bail",
        hindi_title="अपील लंबित रहने तक दंडादेश का निलंबन; अपीलार्थी का जमानत पर छोड़ा जाना",
        category="Appeals Procedure",
        key_ingredients=["Appellate court recording reasons in writing", "Suspension of execution of sentence or order"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="441",
        target_statute="BNSS",
        target_section="491",
        offense_title="Bond of accused and sureties",
        hindi_title="अभियुक्त और प्रतिभुओं का बंधपत्र",
        category="Bail Provisions",
        key_ingredients=["Execution of bond with or without sureties", "Condition to attend at time and place mentioned in bond", "Electronic bonds and verification recognized under BNSS"],
    ),
    ProvisionMapping(
        source_statute="CrPC",
        source_section="442",
        target_statute="BNSS",
        target_section="492",
        offense_title="Discharge from custody",
        hindi_title="अभिरक्षा से उन्मोचन",
        category="Bail Provisions",
        key_ingredients=["Execution of bond leads to immediate release from custody", "Order of release to officer in charge of jail"],
    ),
]

# Evidence crosswalk (IEA <-> BSA)
_IEA_BSA_TABLE: list[ProvisionMapping] = [
    ProvisionMapping(
        source_statute="IEA",
        source_section="27",
        target_statute="BSA",
        target_section="23",
        offense_title="How much of information received from accused may be proved (Discovery of fact)",
        hindi_title="अभियुक्त से प्राप्त सूचना में से कितनी साबित की जा सकेगी (तथ्य की बरामदगी)",
        category="Relevancy of Facts",
        key_ingredients=["Information leading directly to discovery of a distinct fact in consequence of information received"],
    ),
    ProvisionMapping(
        source_statute="IEA",
        source_section="32",
        target_statute="BSA",
        target_section="26",
        offense_title="Cases in which statement of relevant fact by person who is dead or cannot be found is relevant (Dying Declaration)",
        hindi_title="मृत्यु पूर्व कथन (मृत्युकालिक घोषणा)",
        category="Relevancy of Statements",
        key_ingredients=["Statement made by person as to cause of death or circumstances of transaction resulting in death"],
    ),
    ProvisionMapping(
        source_statute="IEA",
        source_section="65B",
        target_statute="BSA",
        target_section="63",
        offense_title="Admissibility of electronic records (Electronic / Digital Evidence Certificate)",
        hindi_title="इलेक्ट्रॉनिक अभिलेखों की ग्राह्यता",
        category="Documentary Evidence",
        key_ingredients=["Electronic record produced by computer/phone", "Certificate identifying electronic record and describing device", "Schedule under BSA with technical specifications"],
    ),
    ProvisionMapping(
        source_statute="IEA",
        source_section="137",
        target_statute="BSA",
        target_section="142",
        offense_title="Examination-in-chief, Cross-examination, and Re-examination of witnesses",
        hindi_title="मुख्य परीक्षा, प्रतिपरीक्षा और पुनःपरीक्षा",
        category="Production of Witnesses",
        key_ingredients=["Order of examinations", "Cross-examination questioning credibility, truthfulness, and bias"],
    ),
    ProvisionMapping(
        source_statute="IEA",
        source_section="25",
        target_statute="BSA",
        target_section="23(1)",
        offense_title="Confession to police officer not to be proved",
        hindi_title="पुलिस अधिकारी से की गई संस्वीकृति का साबित न किया जाना",
        category="Admissions and Confessions",
        key_ingredients=["Confession made to a police officer", "Absolute bar against proof as against accused"],
    ),
    ProvisionMapping(
        source_statute="IEA",
        source_section="45",
        target_statute="BSA",
        target_section="39",
        offense_title="Opinions of experts",
        hindi_title="विशेषज्ञों की राय",
        category="Expert Evidence",
        key_ingredients=["Court opinion on foreign law, science, art, handwriting or fingerprint", "Persons specially skilled are experts"],
    ),
    ProvisionMapping(
        source_statute="IEA",
        source_section="145",
        target_statute="BSA",
        target_section="150",
        offense_title="Cross-examination as to previous statements in writing",
        hindi_title="पूर्वतन लिखित कथनों के बारे में प्रतिपरीक्षा",
        category="Production of Witnesses",
        key_ingredients=["Cross-examination as to previous statements in writing or reduced into writing", "Contradiction of witness by writing"],
    ),
]

# Constitutional articles
_CONSTITUTION_ARTICLES: dict[str, ConstitutionArticle] = {
    "14": ConstitutionArticle(
        article="14",
        title="Equality before law and equal protection of laws",
        hindi_title="विधि के समक्ष समता और विधियों का समान संरक्षण",
        part_or_category="Fundamental Rights (Part III)",
        summary="Prohibits arbitrary state action, ensures non-discrimination and reasonable classification.",
    ),
    "19": ConstitutionArticle(
        article="19",
        title="Protection of certain rights regarding freedom of speech, assembly, movement",
        hindi_title="वाक्-स्वतंत्रता, शांतिपूर्ण सम्मेलन आदि के अधिकारों का संरक्षण",
        part_or_category="Fundamental Rights (Part III)",
        summary="Guarantees fundamental freedoms subject to reasonable restrictions under 19(2)-19(6).",
    ),
    "20": ConstitutionArticle(
        article="20",
        title="Protection in respect of conviction for offenses (Ex-post facto, Double Jeopardy, Self-Incrimination)",
        hindi_title="अपराधों के लिए दोषसिद्धि के संबंध में संरक्षण",
        part_or_category="Fundamental Rights (Part III)",
        summary="Bars retrospective criminal law, double jeopardy (20(2)), and compelled self-incrimination (20(3)).",
    ),
    "21": ConstitutionArticle(
        article="21",
        title="Protection of life and personal liberty",
        hindi_title="प्राण और दैहिक स्वतंत्रता का संरक्षण",
        part_or_category="Fundamental Rights (Part III)",
        summary="No person shall be deprived of life or personal liberty except according to procedure established by law. Encompasses right to fair trial, speedy justice, privacy, and bail.",
    ),
    "22": ConstitutionArticle(
        article="22",
        title="Protection against arrest and detention in certain cases",
        hindi_title="कुछ दशाओं में गिरफ्तारी और निरोध से संरक्षण",
        part_or_category="Fundamental Rights (Part III)",
        summary="Right to be informed of grounds of arrest, right to consult legal practitioner, production before magistrate within 24 hours.",
    ),
    "32": ConstitutionArticle(
        article="32",
        title="Remedies for enforcement of fundamental rights (Supreme Court Writ Jurisdiction)",
        hindi_title="मौलिक अधिकारों को प्रवर्तित कराने के लिए उपचार (सर्वोच्च न्यायालय रिट)",
        part_or_category="Right to Constitutional Remedies (Part III)",
        summary="Heart and soul of the Constitution. Direct petition to Supreme Court for Habeas Corpus, Mandamus, Prohibition, Quo Warranto, and Certiorari.",
    ),
    "44": ConstitutionArticle(
        article="44",
        title="Uniform civil code for the citizens",
        hindi_title="नागरिकों के लिए एक समान नागरिक संहिता (यूसीसी)",
        part_or_category="Directive Principles of State Policy (Part IV)",
        summary="State shall endeavor to secure for citizens a Uniform Civil Code throughout the territory of India, harmonizing marriage, divorce, inheritance, and succession.",
    ),
    "136": ConstitutionArticle(
        article="136",
        title="Special leave to appeal by the Supreme Court (SLP)",
        hindi_title="अपील के लिए सर्वोच्च न्यायालय की विशेष इजाजत",
        part_or_category="Supreme Court (Part V)",
        summary="Extraordinary discretionary power of Supreme Court to grant special leave to appeal from any judgment, decree, determination, sentence or order in any cause or matter passed by any court or tribunal in India.",
    ),
    "226": ConstitutionArticle(
        article="226",
        title="Power of High Courts to issue certain writs",
        hindi_title="कुछ रिट निकालने की उच्च न्यायालय की शक्ति",
        part_or_category="High Courts (Part VI)",
        summary="High Court writ jurisdiction for enforcement of fundamental rights and for any other legal injury or violation.",
    ),
    "227": ConstitutionArticle(
        article="227",
        title="Power of superintendence over all courts by the High Court",
        hindi_title="सभी न्यायालयों के अधीक्षण की उच्च न्यायालय की शक्ति",
        part_or_category="High Courts (Part VI)",
        summary="Every High Court shall have superintendence over all courts and tribunals throughout the territories in relation to which it exercises jurisdiction.",
    ),
}


def _normalize_section(sec: str) -> str:
    cleaned = re.sub(r"[§\s]", "", sec.strip()).upper()
    return cleaned


def resolve_provision(statute: str, section: str, target_era: StatutoryEra) -> ProvisionMapping | None:
    """Resolve a section bidirectionally between historic and 2023 statutes."""
    statute_norm = statute.strip().upper()
    norm_sec = _normalize_section(section)

    all_tables = _IPC_BNS_TABLE + _CRPC_BNSS_TABLE + _IEA_BSA_TABLE

    if target_era == StatutoryEra.NEW_2023:
        # Looking up historic source (IPC, CrPC, IEA) -> target (BNS, BNSS, BSA)
        for row in all_tables:
            if row.source_statute.upper() == statute_norm and _normalize_section(row.source_section) == norm_sec:
                return row
    else:
        # Looking up new source (BNS, BNSS, BSA) -> target historic
        for row in all_tables:
            if row.target_statute.upper() == statute_norm and _normalize_section(row.target_section) == norm_sec:
                # Invert mapping to represent target as old
                return ProvisionMapping(
                    source_statute=row.target_statute,
                    source_section=row.target_section,
                    target_statute=row.source_statute,
                    target_section=row.source_section,
                    offense_title=row.offense_title,
                    hindi_title=row.hindi_title,
                    category=row.category,
                    key_ingredients=row.key_ingredients,
                )

    return None


def get_constitution_article(article_number: str) -> ConstitutionArticle | None:
    clean_num = article_number.strip().upper().replace("ARTICLE", "").replace("अनुच्छेद", "").strip()
    return _CONSTITUTION_ARTICLES.get(clean_num)


def search_crosswalk(query: str, language: str = "en") -> list[ProvisionMapping]:
    """Search crosswalk provisions by title, keyword, section, or Hindi translation."""
    q = query.strip().lower()
    matches: list[ProvisionMapping] = []
    all_tables = _IPC_BNS_TABLE + _CRPC_BNSS_TABLE + _IEA_BSA_TABLE

    for row in all_tables:
        if (
            q in row.source_section.lower()
            or q in row.target_section.lower()
            or q in row.offense_title.lower()
            or q in row.hindi_title.lower()
            or q in row.category.lower()
        ):
            matches.append(row)

    return matches


_ARBITRATION_SECTIONS: dict[str, ArbitrationSection] = {
    "9": ArbitrationSection(
        statute="Arbitration and Conciliation Act, 1996",
        section="9",
        title="Interim measures, etc., by Court",
        subsections={
            "9(1)": "A party may, before or during arbitral proceedings or at any time after the making of the arbitral award but before it is enforced in accordance with section 36, apply to a court for interim measures of protection including preservation, interim custody, or sale of goods, securing amount in dispute, detention, preservation, inspection of property, interim injunction, or appointment of a receiver.",
            "9(2)": "Where, before the commencement of the arbitral proceedings, a Court passes an order for any interim measure of protection under sub-section (1), the arbitral proceedings shall be commenced within a period of ninety days from the date of such order or within such further time as the Court may determine.",
            "9(3)": "Once the arbitral tribunal has been constituted, the Court shall not entertain an application under sub-section (1), unless the Court finds that circumstances exist which may not render the remedy provided under section 17 efficacious.",
        },
        key_ingredients=[
            "Interim protection available before, during arbitration or post-award prior to enforcement",
            "Mandatory commencement of arbitration within 90 days of pre-arbitral Section 9 order (Section 9(2))",
            "Statutory bar on Section 9 court intervention once Arbitral Tribunal is constituted unless Section 17 remedy is inefficacious (Section 9(3))",
            "Injunction against invocation of unconditional bank guarantee requires establishing egregious fraud or irretrievable injustice",
        ],
    ),
    "21": ArbitrationSection(
        statute="Arbitration and Conciliation Act, 1996",
        section="21",
        title="Commencement of arbitral proceedings",
        subsections={
            "21": "Unless otherwise agreed by the parties, the arbitral proceedings in respect of a particular dispute commence on the date on which a request for that dispute to be referred to arbitration is received by the respondent.",
        },
        key_ingredients=[
            "Request for dispute to be referred to arbitration",
            "Commencement date fixed upon receipt of notice by respondent",
            "Preempts the 90-day time bar under Section 9(2) when Section 9 interim relief is granted prior to arbitration",
        ],
    ),
    "11(6)": ArbitrationSection(
        statute="Arbitration and Conciliation Act, 1996",
        section="11(6)",
        title="Appointment of arbitrators by High Court / Supreme Court",
        subsections={
            "11(6)": "Where, under an appointment procedure agreed upon by the parties,— (a) a party fails to act as required under that procedure; or (b) the parties, or the two appointed arbitrators, fail to reach an agreement expected of them under that procedure; or (c) a person, including an institution, fails to perform any function entrusted to him or it under that procedure, a party may request the Supreme Court or, as the case may be, the High Court or any person or institution designated by such Court to take the necessary measure, unless the agreement on the appointment procedure provides other means for securing the appointment.",
        },
        key_ingredients=[
            "Existence of an arbitration agreement and failure of agreed appointment procedure",
            "Expiry of 30 days following service of Section 21 invocation notice without concurrence",
            "Jurisdiction vested in High Court (Commercial Division) based on contractual seat",
            "Appointment of an independent and impartial Sole Arbitrator",
        ],
    ),
    "11": ArbitrationSection(
        statute="Arbitration and Conciliation Act, 1996",
        section="11",
        title="Appointment of arbitrators",
        subsections={
            "11(6)": "Where, under an appointment procedure agreed upon by the parties... a party may request the High Court to take necessary measures.",
        },
        key_ingredients=[
            "Statutory appointment of arbitrator upon default of parties",
        ],
    ),
}


def get_arbitration_section(section_number: str) -> ArbitrationSection | None:
    clean_sec = section_number.strip().upper().replace("SECTION", "").replace("SEC", "").replace("धारा", "").replace(" ", "").strip()
    return _ARBITRATION_SECTIONS.get(clean_sec)


_RERA_SECTIONS: dict[str, RERASection] = {
    "18": RERASection(
        statute="Real Estate (Regulation and Development) Act, 2016",
        section="18",
        title="Return of amount and compensation (Delayed possession remedies)",
        subsections={
            "18(1)": "If the promoter fails to complete or is unable to give possession of an apartment, plot or building in accordance with the terms of the agreement for sale by the date specified therein, he shall be liable on demand to the allottees: (a) in case the allottee wishes to withdraw from the project, to return the amount received with interest at prescribed rate and compensation; (b) where the allottee does not intend to withdraw, to pay interest for every month of delay till handing over possession.",
        },
        key_ingredients=[
            "Promoter failure to deliver possession within agreed contractual period (Clause 11: 36 months)",
            "Allottee statutory right to elect between (a) full refund + interest, or (b) delayed possession interest per month",
            "Prescribed interest rate under HARERA rules is SBI Highest Marginal Cost of Lending Rate (MCLR) + 2%",
        ],
    ),
    "31": RERASection(
        statute="Real Estate (Regulation and Development) Act, 2016",
        section="31",
        title="Filing of complaints with Authority or Adjudicating Officer",
        subsections={
            "31(1)": "Any aggrieved person may file a complaint with the Authority or the adjudicating officer for any violation or contravention of the provisions of this Act or the rules and regulations made thereunder, against any promoter, allottee or real estate agent.",
        },
        key_ingredients=[
            "Statutory complaint mechanism for aggrieved home buyers",
            "Form 'M' filed before the Authority for refund, delay interest, and completion directions",
            "Form 'N' filed before the Adjudicating Officer for compensation and damages",
        ],
    ),
}


def get_rera_section(section_number: str) -> RERASection | None:
    clean_sec = section_number.strip().upper().replace("SECTION", "").replace("SEC", "").replace("धारा", "").replace(" ", "").strip()
    return _RERA_SECTIONS.get(clean_sec)


_RFCTLARR_SECTIONS: dict[str, RFCTLARRSection] = {
    "64": RFCTLARRSection(
        statute="Right to Fair Compensation and Transparency in Land Acquisition, Rehabilitation and Resettlement Act, 2013",
        section="64",
        title="Reference to Authority (Objection to Collector / SLAO Award)",
        subsections={
            "64(1)": "Any person interested who has not accepted the award may, by written application to the Collector, require that the matter be referred by the Collector for the determination of the Authority, whether his objection be to the measurement of the land, the amount of the compensation, the person to whom it is payable, the rights of Rehabilitation and Resettlement, or the apportionment of the compensation among the persons interested.",
            "64(2)": "The application shall state the grounds on which objection to the award is taken: Provided that every such application shall be made within six weeks from the date of the Collector's award if the person was present or represented, or within six weeks of receipt of notice, or within six months from the date of the award, whichever period shall first expire.",
        },
        key_ingredients=[
            "Non-acceptance of Collector / SLAO compensation award",
            "Written reference application to Collector within statutory limitation period (6 weeks / 6 months)",
            "Grounds of objection: undervaluation of market rate under Section 26, denial of 100% Solatium under Section 30(1), or 12% additional compensation under Section 30(3)",
            "Determination by Land Acquisition, Rehabilitation and Resettlement Authority / Reference Court",
        ],
        repealed_statute="Land Acquisition Act, 1894",
        repealed_section="18",
        equivalence_degree="modified",
    ),
    "26": RFCTLARRSection(
        statute="Right to Fair Compensation and Transparency in Land Acquisition, Rehabilitation and Resettlement Act, 2013",
        section="26",
        title="Determination of market value of land by Collector",
        subsections={
            "26(1)": "The Collector shall adopt the following criteria in assessing and determining the market value of the land, namely:— (a) the market value, if any, specified in the Indian Stamp Act, 1899; or (b) the average sale price for similar type of land situated in the nearest village or nearest vicinity area; or (c) consented amount of compensation... whichever is higher.",
        },
        key_ingredients=[
            "Market value determined based on higher of stamp duty circle rate or proximate registered sale exemplars",
            "Multiplication factor applied to rural/semi-urban lands",
        ],
        repealed_statute="Land Acquisition Act, 1894",
        repealed_section="23(1)",
        equivalence_degree="modified",
    ),
    "30(1)": RFCTLARRSection(
        statute="Right to Fair Compensation and Transparency in Land Acquisition, Rehabilitation and Resettlement Act, 2013",
        section="30(1)",
        title="Award of Solatium",
        subsections={
            "30(1)": "The Collector having determined the total compensation to be paid, shall, to arrive at the final award, impose a 'Solatium' amount equivalent to one hundred per cent. of the compensation amount.",
        },
        key_ingredients=[
            "Mandatory 100% Solatium over and above the determined market value of land and assets",
            "Solatium in addition to all other compensation packages",
        ],
        repealed_statute="Land Acquisition Act, 1894",
        repealed_section="23(2)",
        equivalence_degree="modified",
    ),
    "30(3)": RFCTLARRSection(
        statute="Right to Fair Compensation and Transparency in Land Acquisition, Rehabilitation and Resettlement Act, 2013",
        section="30(3)",
        title="Additional compensation on market value",
        subsections={
            "30(3)": "In addition to the market value of the land... the Collector shall in every case award an amount calculated at the rate of twelve per cent. per annum on such market value for the period commencing on and from the date of the publication of the notification... to the date of the award of the Collector or the date of taking possession of the land, whichever is earlier.",
        },
        key_ingredients=[
            "12% per annum additional compensation calculated on base market value",
            "Calculated from preliminary notification to award date",
        ],
        repealed_statute="Land Acquisition Act, 1894",
        repealed_section="23(1A)",
        equivalence_degree="near-identical",
    ),
}


def get_rfctlarr_section(section_number: str) -> RFCTLARRSection | None:
    clean_sec = section_number.strip().upper().replace("SECTION", "").replace("SEC", "").replace("धारा", "").replace(" ", "").strip()
    return _RFCTLARR_SECTIONS.get(clean_sec)



