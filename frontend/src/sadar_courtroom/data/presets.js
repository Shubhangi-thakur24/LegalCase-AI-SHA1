// ---------------------------------------------------------------------------
// Case presets. Every matter here is an illustrative court-room exercise built
// for argument practice — names, statutes and proceedings are fictional even
// where they follow the form of real Indian pleading.
// ---------------------------------------------------------------------------

export const FICTIONAL_NOTICE =
  'Illustrative matter for rehearsal only. Parties, statutes and proceedings are fictional; form follows Indian pleading practice.'

export const PRESETS = [
  {
    id: 'constitutional',
    tag: 'Constitutional',
    label: 'Writ Petition · Article 226',
    blurb:
      'Prior-sanction condition on publication. Freedoms under Part III, doctrine of proportionality, and the writ court\u2019s reluctance to entertain a challenge before the statutory remedy is worked.',
    title: 'Shreya Nand v. State of Madhya Pradesh & Anr.',
    subject:
      'Writ petition under Article 226 of the Constitution challenging s. 4 of the Madhya Pradesh Public Order (Online Expression) Adhiniyam, 2024, which bars publication of any content concerning a public authority without the prior sanction of the District Magistrate.',
    forum: 'High Court of Madhya Pradesh, Indore Bench',
    jurisdiction: 'High Court of Madhya Pradesh, Indore Bench — Article 226',
    bench: 'Hon\u2019ble Mr. Justice (simulated single Bench)',
    parties: {
      petitioner: { name: 'Shreya Nand', role: 'Journalist, respondent no. 1 to the impugned direction' },
      respondent: { name: 'State of M.P. & District Magistrate, Indore', role: 'State, through the competent authority' },
    },
    facts: [
      'The petitioner is an independent journalist who published a four-part documentary, "Dust and Deeds", on the award and execution of municipal solid-waste contracts in Indore.',
      'On 14 March 2026 the District Magistrate, Indore issued a written direction under s. 4(1) of the Adhiniyam requiring the petitioner to obtain prior sanction before publishing any further "public-interest content" concerning the Indore Municipal Corporation, and directing removal of the existing series.',
      'The petitioner applied for sanction on 20 March 2026. No order was communicated within the ninety days prescribed by s. 4(3), with the consequence that the application stands refused by fiction of law.',
      'On 2 July 2026 an FIR was registered against the petitioner under s. 8 of the Adhiniyam for publishing the fourth part of the series without sanction.',
      'The petitioner has not challenged the vires of any other provision, and no representation has been made to the State Government under s. 5.',
    ],
    relief: [
      'Declare s. 4 of the Adhiniyam ultra vires Articles 14, 19(1)(a), 19(2) and 21 of the Constitution.',
      'Issue a writ of certiorari quashing the direction dated 14.03.2026 and FIR No. 0412/2026 registered at Police Station Sanyogitaganj.',
      'Stay the operation of s. 4(1) and all further proceedings in the said FIR pending hearing.',
      'Award costs of the petition.',
    ],
    statutes: [
      'Constitution of India — Arts. 14, 19(1)(a), 19(2), 21, 32, 226',
      'M.P. Public Order (Online Expression) Adhiniyam, 2024 — ss. 3, 4, 5, 8 [illustrative]',
      'Bharatiya Nagarik Suraksha Sanhita, 2023 — s. 528 (inherent powers of the High Court)',
      'M.P. High Court Rules, 2008 — writ petition practice',
    ],
    authorities: [
      'Romesh Thappar v. State of Madras, AIR 1950 SC 124',
      'K.A. Abbas v. Union of India, (1970) 2 SCC 780',
      'Om Kumar v. Union of India, (2001) 2 SCC 386',
      'Anuradha Bhasin v. Union of India, (2020) 3 SCC 637',
      'Modern Dental College v. State of M.P., (2016) 7 SCC 353',
      'K.S. Puttaswamy v. Union of India, (2017) 10 SCC 1',
    ],
    documents: [
      { mark: 'P-1', label: 'Writ petition with affidavit and index' },
      { mark: 'P-2', label: 'Impugned direction dated 14.03.2026 (District Magistrate, Indore)' },
      { mark: 'P-3', label: 'Application for prior sanction dated 20.03.2026 with acknowledgement' },
      { mark: 'P-4', label: 'Transcript and master of the documentary "Dust and Deeds"' },
      { mark: 'P-5', label: 'FIR No. 0412/2026, P.S. Sanyogitaganj' },
      { mark: 'R-1', label: 'Return by the State with affidavit of the District Magistrate' },
      { mark: 'R-2', label: 'Notification dated 09.01.2026 under s. 3 (scheduled authorities)' },
    ],
    witnesses: [
      {
        id: 'RW-1',
        name: 'Shri R. K. Malviya, IAS',
        role: 'District Magistrate, Indore — deponent of the return',
        lines: [
          'The sanction requirement is an administrative filter, not a prior restraint. It is exercised within ninety days and is amenable to reasons.',
          'The direction of 14.03.2026 was issued on the basis of a law-and-order assessment placed on file; I am unable to point to any material that the petitioner\u2019s series caused a breach of peace.',
          'I am not the appellate authority under s. 5. The petitioner was free to prefer a representation to the State Government.',
          'The ninety-day period in my office runs from the date of receipt, and there is no record of the receipt of the application dated 20.03.2026 in the sanction register.',
        ],
      },
      {
        id: 'PW-1',
        name: 'Shreya Nand',
        role: 'Petitioner — deponent',
        lines: [
          'I have published on municipal contracts for eleven years and have never been asked for a sanction before publication until March 2026.',
          'The removal direction reached me at 9.40 p.m. on 14.03.2026 with a compliance window of twelve hours.',
          'I filed the sanction application myself and hold the acknowledgement bearing the receiving stamp of the Collector\u2019s office.',
        ],
      },
    ],
    issuesSeed: [
      'Whether s. 4 is a reasonable restriction within Art. 19(2), or a licensing regime over speech with no nexus to the listed grounds.',
      'Whether the writ court should decline relief because the alternative statutory remedy under s. 5 has not been exhausted.',
      'Whether the direction of 14.03.2026 is a quasi-judicial order or an administrative instruction, and the standard of review that follows.',
      'Whether the chilling effect of a prior sanction can be compensated by reading in safeguards.',
    ],
  },

  {
    id: 'commercial',
    tag: 'Commercial',
    label: 'Section 9 Application · Arbitration',
    blurb:
      'Interim measures against a first-demand performance bank guarantee. Fraud and irretrievable injustice, the s. 9 threshold, and the commercial court\u2019s restraint on injuncting guarantees.',
    title: 'Meridian Infra LLP v. Sagar Cement Ltd.',
    subject:
      'Application under s. 9 of the Arbitration and Conciliation Act, 1996 for interim measures restraining invocation and encashment of a performance bank guarantee of \u20b93.20 crore pending constitution of the arbitral tribunal.',
    forum: 'Commercial Court at Indore, Madhya Pradesh',
    jurisdiction: 'Commercial Court, Indore — s. 9, Arbitration and Conciliation Act, 1996',
    bench: 'Hon\u2019ble District Judge (Commercial Court), Indore',
    parties: {
      petitioner: { name: 'Meridian Infra LLP', role: 'Sub-contractor under EPC subcontract dated 12.01.2024' },
      respondent: { name: 'Sagar Cement Ltd.', role: 'Principal employer' },
    },
    facts: [
      'By an EPC subcontract dated 12.01.2024 the petitioner undertook mechanical erection work at the respondent\u2019s grinding unit at Dhar for \u20b914.60 crore, with a completion period of eighteen months.',
      'The petitioner furnished Performance Bank Guarantee No. 0442/PBG/2024 dated 04.02.2024 for \u20b93.20 crore issued by Bank of Baroda, payable on first demand and expressed to be irrevocable.',
      'The site was handed over in three tranches, the last on 02.12.2024, and the respondent\u2019s design drawings for the pre-heater were released eleven weeks late. The petitioner sought extension of time on 11.04.2026 and again on 02.07.2026; neither application has been decided.',
      'On 09.09.2026 the respondent terminated the subcontract for alleged delay, reserving its rights against the guarantee.',
      'On 21.10.2026 the respondent addressed an invocation letter to the bank demanding payment within seven days, and simultaneously rejected the petitioner\u2019s claim of \u20b95.40 crore towards idle establishment and escalation.',
      'The petitioner invoked arbitration by notice dated 24.10.2026 under clause 27 of the subcontract and has filed the disclosure required by s. 9(3). The tribunal has not yet been constituted and the s. 11 application is pending.',
    ],
    relief: [
      'Restrain the respondent and Bank of Baroda from invoking and encashing PBG No. 0442/PBG/2024 pending constitution of the arbitral tribunal.',
      'In the alternative, direct the respondent to keep the guarantee alive without encashment, on the petitioner furnishing a counter-guarantee or an unconditional undertaking pending award.',
      'Direct preservation of all project records, correspondence and site registers under s. 9(2)(e).',
      'Costs of the application.',
    ],
    statutes: [
      'Arbitration and Conciliation Act, 1996 — ss. 2(1)(c), 9, 9(2), 9(3), 11(6), 12(5), 17, 34',
      'Indian Contract Act, 1872 — ss. 23, 39, 52, 55, 73, 126, 128',
      'Commercial Courts Act, 2015 — ss. 2(1)(c), 12A, 16',
      'Specific Relief Act, 1963 — s. 14, s. 41(e)',
      'Bharatiya Sakshya Adhiniyam, 2023 — documentary proof (corresponding to ss. 61\u201373, IEA)',
    ],
    authorities: [
      'U.P. Cooperative Federation Ltd. v. Singh Consultants & Engineers (P) Ltd., (1988) 1 SCC 174',
      'Svenska Handelsbanken v. Indian Charge Chrome, (1994) 1 SCC 502',
      'Himadri Chemicals Industries Ltd. v. Coal Tar Refining Co., (2007) 8 SCC 110',
      'Vinitec Electronics (P) Ltd. v. HCL Infosystems Ltd., (2008) 1 SCC 544',
      'Hindustan Construction Co. Ltd. v. State of Bihar, (1999) 8 SCC 436',
    ],
    documents: [
      { mark: 'A-1', label: 'EPC subcontract dated 12.01.2024 with clause 27' },
      { mark: 'A-2', label: 'PBG No. 0442/PBG/2024, Bank of Baroda, \u20b93.20 crore' },
      { mark: 'A-3', label: 'Extension of time applications dated 11.04.2026 and 02.07.2026' },
      { mark: 'A-4', label: 'Termination letter dated 09.09.2026' },
      { mark: 'A-5', label: 'Invocation letter dated 21.10.2026' },
      { mark: 'A-6', label: 's. 21 notice and s. 9(3) disclosure dated 24.10.2026' },
      { mark: 'R-1', label: 'Reply and objections of the respondent' },
      { mark: 'R-2', label: 'Minutes of the site handover meeting dated 27.02.2024' },
    ],
    witnesses: [
      {
        id: 'PW-1',
        name: 'Shri Anil Katare',
        role: 'Authorised signatory, Meridian Infra LLP',
        lines: [
          'The pre-heater drawings were released in March 2025 though the agreed release date was December 2024. The delay cascaded through the entire sequence.',
          'We have mobilised \u20b92.10 crore of plant and machinery which remains at site and is now exposed to the respondent\u2019s retention rights.',
          'The invocation came eleven days after termination and two days before the meeting fixed to reconcile the final bill.',
          'The counter-guarantee of \u20b93.20 crore can be furnished within one week if the Court so directs; our bank has conveyed its willingness on 26.10.2026.',
        ],
      },
      {
        id: 'RW-1',
        name: 'Smt. Vandana Jain',
        role: 'Project Manager, Sagar Cement Ltd.',
        lines: [
          'The guarantee is an unconditional bank undertaking. Any interference converts a bank instrument into a disputed security.',
          'We assessed liquidated damages at \u20b94.80 crore for the delay, of which the guarantee covers a part only.',
          'The termination was recommended by the consultant on 02.09.2026 after two show-cause notices.',
        ],
      },
    ],
    issuesSeed: [
      'Whether the invocation falls within the recognised exceptions of fraud of an egregious nature and irretrievable injustice.',
      'Whether the s. 9 threshold in para 21 of the Himadri Chemicals formulation — a strong prima facie case, and balance of convenience — is met.',
      'Whether the relief sought would, in substance, stall a legitimate demand under an unconditional guarantee and amount to a restraint on the bank\u2019s autonomy.',
      'Whether the respondent\u2019s inaction on the extension applications vitiates the invocation or is a matter for the tribunal.',
      'Whether s. 12A pre-institution mediation applies, and whether urgency under s. 9(1) is established.',
    ],
  },

  {
    id: 'property',
    tag: 'Property',
    label: 'Declaration & Injunction · O. XXXIX',
    blurb:
      'Title, a disputed registered sale deed, an unregistered agreement to sell and a plea of adverse possession. The three-fold injunction test and the limits of mutation entries.',
    title: 'Rukmini Bai (since deceased) through LRs v. Devendra Kumar Soni',
    subject:
      'Suit for declaration of title, cancellation of a registered sale deed dated 18.06.2024, permanent injunction, and an application under Order XXXIX rules 1 and 2 CPC over a residential house at Mandu Road, Dhar.',
    forum: 'Court of the Civil Judge, Senior Division, Dhar (M.P.)',
    jurisdiction: 'Civil Judge, Senior Division, Dhar — suit valuation \u20b928.40 lakh',
    bench: 'Hon\u2019ble Civil Judge, Senior Division, Dhar',
    parties: {
      petitioner: { name: 'Rukmini Bai (deceased), through LRs', role: 'Plaintiff — widow of the recorded owner' },
      respondent: { name: 'Devendra Kumar Soni', role: 'Defendant — purchaser under the impugned deed' },
    },
    facts: [
      'The suit house, Municipal No. 14/3, Mandu Road, Dhar (plot 3,400 sq. ft.), was purchased by Ramlal, the plaintiff\u2019s husband, under a registered sale deed dated 21.06.1978. Ramlal died intestate on 04.02.2011, leaving the plaintiff and three children.',
      'The plaintiff has remained in possession throughout. Municipal tax receipts from 1978, a domestic electricity connection in Ramlal\u2019s name later transferred to the plaintiff, and the original title deed are produced.',
      'The defendant claims title under a registered sale deed dated 18.06.2024, stated to have been executed by the plaintiff\u2019s eldest son. The plaintiff alleges that her signature on the deed and on the no-objection certificate was forged, and that she never appeared before the Sub-Registrar.',
      'The defendant further pleads an unregistered agreement to sell dated 05.09.2009 in his favour, part-payment of \u20b96 lakh, and adverse possession "since 1994". He applied for mutation of his name in the municipal register, which was allowed on 03.08.2026.',
      'On 12.09.2026 the defendant\u2019s men attempted to erect a boundary wall over the front verandah; a police complaint dated 13.09.2026 followed. The suit and the O. XXXIX application were filed on 20.09.2026.',
    ],
    relief: [
      'Declare the plaintiff as owner in possession of the suit property.',
      'Cancel the registered sale deed dated 18.06.2024 and set aside mutation order dated 03.08.2026.',
      'Permanently restrain the defendant from alienating, encumbering or interfering with the plaintiff\u2019s possession.',
      'Grant interim injunction under Order XXXIX rules 1 and 2 CPC pending disposal of the suit.',
      'Award damages of \u20b925,000 per month from the date of dispossession and costs.',
    ],
    statutes: [
      'Code of Civil Procedure, 1908 — O. VI r. 17, O. VII r. 11, O. XXXIX rr. 1\u20132, s. 151',
      'Transfer of Property Act, 1882 — ss. 54, 58, 122',
      'Registration Act, 1908 — ss. 17, 32, 35, 49',
      'Specific Relief Act, 1963 — ss. 34, 38, 41(i)',
      'Limitation Act, 1963 — Arts. 58, 65, 113, 136',
      'M.P. Land Revenue Code, 1959 — ss. 109, 111 (mutation is fiscal, not a title adjudication)',
      'Bharatiya Sakshya Adhiniyam, 2023 — documentary evidence; proof of execution (corresponding to ss. 61\u201373, IEA)',
    ],
    authorities: [
      'Anathula Sudhakar v. P. Buchi Reddy, (2008) 4 SCC 594',
      'Hero Vinoth (Minor) v. Seshammal, (2006) 5 SCC 545',
      'Karnataka Board of Wakf v. Government of India, (2004) 10 SCC 779',
      'Suraj Lamp & Industries v. State of Haryana, (2012) 1 SCC 656',
      'Ramjas Foundation v. Union of India, (2010) 14 SCC 38',
    ],
    documents: [
      { mark: 'P-1', label: 'Registered sale deed dated 21.06.1978 in favour of Ramlal (original)' },
      { mark: 'P-2', label: 'Municipal tax receipts, 1978 to 2026 (compilation, 26 items)' },
      { mark: 'P-3', label: 'Death certificate of Ramlal dated 09.02.2011' },
      { mark: 'P-4', label: 'Certified copy of the sale deed dated 18.06.2024' },
      { mark: 'P-5', label: 'Mutation order dated 03.08.2026 and notice' },
      { mark: 'P-6', label: 'Site plan prepared by a licensed surveyor' },
      { mark: 'P-7', label: 'Photographs dated 12.09.2026 and police complaint dated 13.09.2026' },
      { mark: 'D-1', label: 'Unregistered agreement to sell dated 05.09.2009' },
      { mark: 'D-2', label: 'Khasra and municipal register extracts' },
    ],
    witnesses: [
      {
        id: 'DW-1',
        name: 'Devendra Kumar Soni',
        role: 'Defendant',
        lines: [
          'I paid \u20b96 lakh in cash in 2009 and have been in possession of the rear portion since 1994, long before the agreement was written.',
          'I purchased the property for \u20b942 lakh in 2024 from the plaintiff\u2019s son, who told me he had a general power of attorney from his mother.',
          'The municipal register stands in my name and I pay the tax. The plaintiff has never objected to my possession until September 2026.',
          'I did not verify the power of attorney in the Sub-Registrar\u2019s records before payment.',
        ],
      },
      {
        id: 'PW-2',
        name: 'Smt. Kamla Bai',
        role: 'Plaintiff-side witness — neighbour and attesting witness, 1978 deed',
        lines: [
          'I was present in 1978 when Ramlal purchased the house, and I have been the tenant of the front room at \u20b91,200 per month since 1996.',
          'The defendant has never occupied the house. The rear room was used by Ramlal\u2019s family for storage until last year.',
          'Rukmini Bai was bedridden from March 2024 and could not have travelled to the Sub-Registrar\u2019s office in June 2024.',
        ],
      },
    ],
    issuesSeed: [
      'Whether the plaintiff has proved title, and whether a declaration is necessary given that the plaint asserts settled possession.',
      'Whether the sale deed dated 18.06.2024 is void ab initio for want of title and for fraud, or merely voidable.',
      'Whether the unregistered agreement to sell dated 05.09.2009 creates any right in the defendant, and whether oral evidence is admissible to vary it.',
      'Whether the plea of adverse possession is pleaded with the necessary specificity and whether it can run against a co-heir.',
      'Whether the three-fold test under O. XXXIX rr. 1\u20132 is satisfied and whether the mutation order has any evidentiary value on title.',
    ],
  },
]

export const CUSTOM_TEMPLATE = {
  id: 'custom',
  tag: 'Custom',
  label: 'Custom matter',
  blurb: 'Plead your own facts. The five agents read the record you supply and build their analysis from it.',
  title: 'Custom matter',
  subject: '',
  forum: '',
  jurisdiction: '',
  bench: '',
  parties: {
    petitioner: { name: 'Petitioner / Plaintiff', role: '' },
    respondent: { name: 'Respondent / Defendant', role: '' },
  },
  facts: [],
  relief: [],
  statutes: [],
  authorities: [],
  documents: [],
  witnesses: [],
  issuesSeed: [],
}

export function presetById(id) {
  return PRESETS.find((p) => p.id === id) || null
}
