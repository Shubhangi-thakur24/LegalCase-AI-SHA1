// ---------------------------------------------------------------------------
// Lens library.
//
// Each lens is a compact unit of legal reasoning tied to a family of statutory
// and factual signals. The agent engine scores every lens against the record
// and the advocate's own submissions, then assembles five distinct briefs.
// Lens text is written in the register of Indian written submissions.
// ---------------------------------------------------------------------------

export const BASE_LENSES = [
  {
    id: 'maintainability',
    label: 'Maintainability & locus',
    test: /maintainab|locus|cause of action|jurisdiction|territorial|pecuniary|barred|res judicata|entertainab/i,
    base: 3,
    petitioner: {
      issues: ['Whether the petition discloses a cause of action and is maintainable in this forum.'],
      arguments: [
        {
          h: 'The forum is the correct one and the question is not academic',
          t: 'The cause of action arises within the territorial limits of this Court, the petitioner is directly affected by the impugned action, and the relief sought is one this Court is competent to grant. Locus does not require the petitioner to have exhausted every departmental avenue before asserting a legal injury.',
        },
      ],
      risks: ['Locus will be tested against the pleadings, not the affidavit — keep the injury personal and specific.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the petition is maintainable at all, being premature or academic.'],
      arguments: [
        {
          h: 'Prematurity is a threshold objection, not a technicality',
          t: 'A petition filed before the statutory mechanism has run its course invites the Court to speculate on facts that have not crystallised. Threshold objections go to jurisdiction and may be raised at any stage.',
        },
      ],
      risks: ['An over-broad maintainability objection buys the Bench the easiest route to dismissal — but also signals a weak merits case.'],
      notes: [],
    },
    judge: {
      issues: ['Maintainability is to be decided before the merits and recorded in the order.'],
      concerns: ['Cause of action and locus standi must be pleaded with specificity, not inferred.'],
      questions: [
        'Learned counsel, before you go to the merits — what is the source of the petitioner\u2019s right to be in this Court?',
        'Which paragraph of the record establishes the cause of action? Take me to it.',
      ],
    },
    procedure: {
      notes: [
        'Index and pagination to be verified at the filing counter; a defective index is a listed objection.',
        'Vakalatnama, court-fee and the affidavit accompanying the pleading must be on record before the matter is argued.',
      ],
    },
    witness: { notes: ['A party cannot prove its own pleading by assertion; the deponent speaks to facts within knowledge.'] },
  },
  {
    id: 'limitation',
    label: 'Limitation & delay',
    test: /limitation|time[- ]barred|delay|laches|condon|period of|three years|within \d+ (?:days|weeks|months|years)/i,
    base: 2,
    petitioner: {
      issues: ['Whether the action is within the period prescribed by the Limitation Act, 1963.'],
      arguments: [
        {
          h: 'The cause of action is of recent origin',
          t: 'The right to sue accrued on the date of the impugned act and not on the date of the underlying dispute. Limitation runs from the breach complained of, and the plaint sets out that date on its face.',
        },
      ],
      risks: ['Any gap between the impugned date and the filing date must be explained in the plaint itself, not in argument.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the action is barred by limitation and, alternatively, by laches.'],
      arguments: [
        {
          h: 'A belated challenge cannot be converted into urgency by the filing of a stay application',
          t: 'The relief is time-barred by the plain terms of the statute and, in any event, the petitioner\u2019s unexplained delay has altered the equities. A litigant who sleeps on a right is not entitled to an interlocutory remedy that anticipates the final outcome.',
        },
      ],
      risks: ['Limitation is a mixed question of fact and law and may not be decided without evidence in a summary proceeding.'],
      notes: [],
    },
    judge: {
      issues: ['Limitation, if apparent from the record, may be raised by the Court itself.'],
      concerns: ['Delay in an interlocutory application must be explained against the specific date of knowledge.'],
      questions: [
        'What is the date of knowledge you rely upon, and where is it pleaded?',
        'If the limitation is three years, what is the terminus a quo on your own pleading?',
      ],
    },
    procedure: {
      notes: [
        'An application for condonation of delay requires a separate affidavit setting out each day of the delay, not a general averment.',
        'Delay beyond the statutory window may attract an application under s. 5 of the Limitation Act with an independent application to register.',
      ],
    },
    witness: { notes: ['Testimony on the date of knowledge must withstand cross-examination against the documentary trail.'] },
  },
  {
    id: 'pleadings',
    label: 'Pleadings & record',
    test: /pleading|plaint|written statement|affidavit|annexure|document|record|exhibit|amendment/i,
    base: 2,
    petitioner: {
      issues: ['Whether the pleadings are sufficient to support the relief sought and the evidence tendered.'],
      arguments: [
        {
          h: 'The plea and the proof are in alignment',
          t: 'Every ingredient of the relief is pleaded, supported by a document on record and spoken to on affidavit. The respondent cannot complain of surprise where the document it now objects to was filed with the petition and is referred to in the index.',
        },
      ],
      risks: ['A plea not taken in the pleading cannot be argued at the bar; new points must not be introduced in rejoinder.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the petitioner may be permitted to travel beyond the pleaded case.'],
      arguments: [
        {
          h: 'The argument at the bar exceeds the pleading',
          t: 'No foundation is laid in the pleading for the proposition now advanced. A submission that has no pleading behind it and no document to support it is an argument, not a case, and cannot be the basis of a finding.',
        },
      ],
      risks: ['Objections to documents must be taken at the stage of marking, not reserved for final argument.'],
      notes: [],
    },
    judge: {
      issues: ['The Court will confine the parties to their pleadings and to the documents actually on record.'],
      concerns: ['Unmarked documents cannot be read as evidence merely because they appear in a compilation.'],
      questions: [
        'Is this document marked? If it is not marked, I cannot look at it.',
        'Where in the pleading have you taken this plea? Read the paragraph to me.',
      ],
    },
    procedure: {
      notes: [
        'Compilation of documents to be filed in a paginated bundle with a synopsis; fresh documents to be accompanied by an application.',
        'Service of the pleading on the opposite side must be completed and proof of service placed on the file before the return date.',
      ],
    },
    witness: { notes: ['Marking of a document does not prove its contents; proof is a separate step.'] },
  },
  {
    id: 'evidence',
    label: 'Evidence & onus',
    test: /evidence|proof|burden|onus|witness|examination|cross[- ]examination|testimony|presumption/i,
    base: 2,
    petitioner: {
      issues: ['Whether the onus discharged by the petitioner meets the standard the proceeding requires.'],
      arguments: [
        {
          h: 'The onus is discharged on the material on record',
          t: 'Where a document is produced from proper custody and its execution is spoken to, a presumption of genuineness arises. The petitioner has done what the law asks; the burden now shifts to the party asserting the contrary.',
        },
      ],
      risks: ['Prima facie satisfaction is not proof — do not argue the final standard at an interlocutory stage.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the petitioner has proved the foundational facts on which the presumption rests.'],
      arguments: [
        {
          h: 'The presumption cannot substitute for proof of execution',
          t: 'Before any presumption is available, execution must be established. The record shows no attesting witness examined and no admission of signature. The petitioner asks the Court to presume the very fact in issue.',
        },
      ],
      risks: ['An evidentiary objection not taken at the right stage is lost.'],
      notes: [],
    },
    judge: {
      issues: ['The standard at this stage is prima facie satisfaction, not final proof.'],
      concerns: ['Affidavit evidence must be tested where facts are sharply disputed.'],
      questions: [
        'Who is your attesting witness, and will you examine him?',
        'Is there anything beyond the affidavit to support this assertion?',
      ],
    },
    procedure: {
      notes: [
        'The Bharatiya Sakshya Adhiniyam, 2023 governs proof of documents; electronic records require a certificate in the prescribed form.',
        'Examination-in-chief may be by affidavit; the deponent must be tendered for cross-examination when called upon.',
      ],
    },
    witness: { notes: ['Every answer in chief should have a document or a date behind it.'] },
  },
  {
    id: 'relief',
    label: 'Relief & moulding',
    test: /relief|prayer|injunction|stay|direction|declar|quash|writ|costs|mould/i,
    base: 3,
    petitioner: {
      issues: ['Whether the relief sought is precise, grantable and capable of supervision by the Court.'],
      arguments: [
        {
          h: 'The prayer is specific and the interim relief preserves the subject matter',
          t: 'The Court is asked to do a defined thing and nothing more. The interim relief is calibrated to hold the field until adjudication without granting the final relief at an interlocutory stage.',
        },
      ],
      risks: ['A prayer that travels beyond the pleading will be met with the objection that the Court cannot grant what was never asked.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the relief, if granted, would dispose of the suit or petition itself.'],
      arguments: [
        {
          h: 'The interim prayer is the final prayer in disguise',
          t: 'What is sought by way of an interlocutory direction is precisely what the final adjudication would yield. Relief of that character is refused as a matter of settled practice.',
        },
      ],
      risks: ['Non-compliance with an interlocutory direction carries consequences; advise the client accordingly.'],
      notes: [],
    },
    judge: {
      issues: ['The Court will grant the minimum relief necessary to preserve the subject matter.'],
      concerns: ['An interim order must be capable of being undone; otherwise it is a final order without trial.'],
      questions: [
        'If I grant this today, what remains for final adjudication?',
        'Are you offering an undertaking as to damages?',
      ],
    },
    procedure: {
      notes: [
        'Every interlocutory application must state whether the opposite party has been served and whether an affidavit of urgency is filed.',
        'Orders granting ex parte relief must record reasons and carry a returnable date.',
      ],
    },
    witness: { notes: ['The witness should be able to explain the practical effect of the relief on the ground.'] },
  },
]

export const LENSES = [
  /* ---------------------------------------------------------------- speech */
  {
    id: 'speech',
    domain: ['writ', 'criminal'],
    label: 'Freedoms of expression',
    test: /19\(1\)\(a\)|19\(2\)|freedom of (speech|expression)|article 19|press freedom|journalis|publication|publish|broadcast|media house|chilling effect|prior restraint|protest|demonstration|expression/i,
    weight: 7,
    petitioner: {
      issues: [
        'Whether the restriction is a reasonable restriction within Art. 19(2) or an unauthorised licensing requirement.',
        'Whether prior restraint is permissible at all where the grounds in Art. 19(2) are not engaged on the face of the impugned provision.',
      ],
      arguments: [
        {
          h: 'A sanction before publication is a licensing regime, and licensing of speech has never survived Art. 19(2)',
          t: 'Article 19(2) permits the State to impose reasonable restrictions on the grounds listed; it does not permit the State to decide in advance who may speak. The impugned section substitutes the executive\u2019s permission for judicial scrutiny and, in operation, reverses the burden: the speaker must establish his entitlement before he can publish.',
        },
        {
          h: 'There is no proximate nexus with public order on the face of s. 4',
          t: 'A law that begins with "any content concerning a public authority" is not addressed to public order at all; it is addressed to criticism. The nexus between the ground invoked and the restriction must appear from the statute, not from the material gathered later in a return.',
        },
        {
          h: 'The chilling effect is the operation of the provision, not an incidental consequence',
          t: 'Where publication carries criminal liability for want of a permission that is granted or refused in the untrammelled discretion of an officer, the rational speaker self-censors. That effect is not speculative; the petitioner\u2019s own series was withdrawn in twelve hours.',
        },
      ],
      risks: [
        'The Bench will ask what narrower restriction the State could have adopted — be ready with an alternative model (post-publication sanction, time-bound statutory disposal).',
        'Do not overstate the absolute character of Art. 19(1)(a); concede the ground of restriction and contest the reasonableness.',
      ],
      notes: ['Keep the distinction between s. 3 (scheduled authorities) and s. 4 (prior sanction) live; the return conflates them.'],
    },
    respondent: {
      issues: [
        'Whether the sanction requirement is a procedural safeguard that leaves the right intact.',
        'Whether the State\u2019s material discloses a legitimate concern that justifies the measure.',
      ],
      arguments: [
        {
          h: 'The restriction operates only on a narrow category and is time-bound',
          t: 'The requirement applies only to scheduled authorities, the authority is required to act within ninety days, and the refusal is reasoned and reviewable. A measure of that shape does not extinguish the right; it regulates the manner of its exercise.',
        },
        {
          h: 'The right to publish is not a right to publication without responsibility',
          t: 'Art. 19(1)(a) has always been read with the responsibilities that accompany it. The State is entitled to a period in which to verify material concerning public authorities before it becomes irreversible in the public domain.',
        },
      ],
      risks: ['The return does not identify a single incident of law and order arising from the series; that gap is the State\u2019s greatest exposure.'],
      notes: ['Emphasise the reading-down option as an alternative to striking down.'],
    },
    judge: {
      issues: [
        'Whether the provision is saved by reading in a timeline and a reasoned-order requirement, or whether the chilling effect is inherent.',
        'Whether the petitioner has demonstrated a concrete injury or merely a theoretical one.',
      ],
      concerns: ['Prior restraint calls for strict scrutiny of necessity and of the absence of a less restrictive alternative.'],
      questions: [
        'If the sanction is a mere formality, why did the authority take ninety days and pass no order at all?',
        'What is the least restrictive measure available to the State? Tell me, and tell me why that would not do.',
        'Does your case survive if I read s. 4 as requiring a decision within fifteen days, with reasons?',
      ],
    },
    procedure: {
      notes: [
        'Writ proceedings are decided on affidavits; a rejoinder to the return must be filed if new material is introduced.',
        'Interim relief in a vires challenge is ordinarily confined to the petitioner unless the Court grants a wider stay with reasons.',
      ],
    },
    witness: {
      notes: ['The deponent must speak to the file — who applied, on what date, and under whose signature.'],
    },
  },

  /* -------------------------------------------------------------- equality */
  {
    id: 'equality',
    domain: ['writ', 'criminal'],
    label: 'Equality & arbitrariness',
    test: /article 14|art\. 14|equality|equal protection|discriminat|arbitrar|classificat|manifest arbitr|reasonableness|rational nexus/i,
    weight: 5,
    petitioner: {
      issues: ['Whether the classification under the impugned provision has a rational nexus with its object.'],
      arguments: [
        {
          h: 'The classification is speaker-based, not harm-based',
          t: 'The provision distinguishes between content concerning a public authority and content concerning everyone else, without any reference to falsity, malice or harm. A classification drawn on the identity of the subject rather than the character of the speech has no rational nexus with public order.',
        },
        {
          h: 'Unfettered discretion is itself an equality violation',
          t: 'Where the statute confers a discretion without policy, limit or procedure, the vice is not in its exercise in a given case but in its existence. That is the settled content of Art. 14 as applied to discretionary licensing.',
        },
      ],
      risks: ['Arbitrariness arguments can drift; anchor each to a pleaded fact of differential treatment.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the Legislature is entitled to a margin of appreciation in classifying speech concerning public authorities.'],
      arguments: [
        {
          h: 'The classification is founded on an intelligible differentia',
          t: 'Content concerning public authorities occupies a distinct field because of the institutional consequences of unverified publication. The differentia is intelligible and bears a rational relation to the object of orderly administration.',
        },
      ],
      risks: ['Presumption of constitutionality is a rule of interpretation, not a substitute for material.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the provision survives the manifest-arbitrariness standard.'],
      concerns: ['A statutory discretion with no guiding principle fails the second limb of Art. 14 analysis.'],
      questions: [
        'What is the intelligible differentia, and how does it connect to the object?',
        'Which other statute in the State employs a comparable filter?',
      ],
    },
    procedure: { notes: ['The vires challenge requires notice to the Advocate General in a suitable case.'] },
    witness: { notes: ['The deponent should be asked whether any comparable category was similarly regulated.'] },
  },

  /* ---------------------------------------------------------- life / liberty */
  {
    id: 'liberty',
    domain: ['writ', 'criminal'],
    label: 'Life, liberty & proportionality',
    test: /\b21\b|life and personal liberty|personal liberty|dignity|privacy|proportionality|procedure established by law|due process|criminal|fir|prosecut/i,
    weight: 5,
    petitioner: {
      issues: ['Whether the procedure established by law is fair, just and reasonable, and whether the measure is proportionate.'],
      arguments: [
        {
          h: 'Art. 21 requires the least restrictive means, and a criminal sanction for unprotected speech is not that',
          t: 'The threat of prosecution under s. 8 operates directly on personal liberty. Applying the four-limb proportionality standard, the measure must serve a legitimate goal, be rationally connected to it, be necessary in the sense that no less restrictive alternative exists, and be balanced against the incursion.',
        },
      ],
      risks: ['Keep the criminal process challenge distinct from the vires challenge; they attract different standards.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether a criminal sanction attached to a regulatory requirement is disproportionate per se.'],
      arguments: [
        {
          h: 'Penalty is the means by which a regulatory requirement is made effective',
          t: 'A requirement without a sanction is advisory. The legislature has chosen a penal consequence for deliberate non-compliance, and mens rea is embedded in the requirement of knowledge.',
        },
      ],
      risks: ['Any concession that the FIR is a pressure tactic will be used to argue mala fides.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the penal consequence is severable from the regulatory requirement.'],
      concerns: ['Severability must be addressed if the Court is inclined to strike down.'],
      questions: [
        'If I strike down the sanction requirement, what happens to the FIR?',
        'Is the penal provision severable in your submission?',
      ],
    },
    procedure: { notes: ['A prayer for quashing of the FIR under s. 528 BNSS attracts a separate maintainability inquiry.'] },
    witness: { notes: ['The investigating officer, if examined, speaks only to the registration of the FIR.'] },
  },

  /* ------------------------------------------------------------- writ remedy */
  {
    id: 'writ',
    domain: ['writ', 'criminal'],
    label: 'Writ jurisdiction & alternative remedy',
    test: /article 226|art\. 226|article 32|writ|certiorari|mandamus|alternative remedy|statutory remedy|tribunal|appeal/i,
    weight: 6,
    petitioner: {
      issues: ['Whether the existence of an alternative statutory remedy bars the writ petition.'],
      arguments: [
        {
          h: 'Alternative remedy is a self-imposed rule of policy, not a bar to jurisdiction',
          t: 'The rule yields where the order is without jurisdiction, where vires is challenged on a pure question of law requiring no evidence, or where the remedy is illusory. Here the remedy under s. 5 is a representation to the same authority whose direction is impugned — a remedy that is not a remedy.',
        },
        {
          h: 'The challenge is to the provision, and no statutory authority can decide vires',
          t: 'The petitioner does not ask the State Government to hold its own enactment invalid. Once the challenge is to the statute, the writ court is the only forum competent to entertain it.',
        },
      ],
      risks: ['Distinguish "no remedy" from "inconvenient remedy"; the Bench will not accept the former where the latter is the truth.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the petition deserves dismissal on the ground of an efficacious alternative remedy.'],
      arguments: [
        {
          h: 'A statutory right of representation has been conferred and ignored',
          t: 'The legislature has created a specific forum under s. 5 with a power to set aside. The petitioner has not approached it. Discretionary jurisdiction under Art. 226 is not to be exercised to circumvent a mechanism the statute itself provides.',
        },
      ],
      risks: ['A remedy that requires the deciding authority to review itself is weak ground; the Bench will say so.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the alternative remedy is efficacious in substance, and whether the question is one of law alone.'],
      concerns: ['The Court will not ordinarily permit a writ petition to become a substitute appeal.'],
      questions: [
        'Tell me why a representation under s. 5 is not an efficacious remedy.',
        'Is there any disputed question of fact that requires evidence?',
        'If I relegate you to the statutory authority, what happens to your interim protection?',
      ],
    },
    procedure: {
      notes: [
        'A writ petition must be accompanied by a synopsis and list of dates; defective filing attracts an office objection.',
        'Notice before admission may be dispensed with only by a reasoned order.',
      ],
    },
    witness: { notes: ['Nothing in the writ record turns on oral testimony unless the Court directs examination of a deponent.'] },
  },

  /* ------------------------------------------------------------- arbitration */
  {
    id: 'arbitration',
    domain: ['application'],
    label: 'Arbitration & interim measures',
    test: /arbitrat|arbitrator|award|section 9|s\. 9|section 11|s\. 11|section 17|section 34|tribunal|clause 27|conciliation/i,
    weight: 7,
    petitioner: {
      issues: [
        'Whether the Court\u2019s power under s. 9(1) survives the constitution of the tribunal and how urgency is assessed.',
        'Whether the arbitration clause covers the dispute that has arisen.',
      ],
      arguments: [
        {
          h: 'Section 9 relief exists precisely for the interval before the tribunal is constituted',
          t: 'The Court\u2019s jurisdiction is not ousted by the mere invocation of arbitration; it is displaced only when the tribunal is constituted and able to act. The petitioner\u2019s application satisfies the disclosure requirement in s. 9(3), and the urgency is objective — the bank has been called upon to pay within seven days.',
        },
        {
          h: 'The clause is wide and the dispute falls squarely within it',
          t: 'Clause 27 covers "all disputes arising out of or in connection with" the subcontract, including disputes as to its termination. Whether the termination was valid is a dispute arising out of the contract and must go to the tribunal; the interim measure merely holds the ring.',
        },
      ],
      risks: ['Any suggestion that the s. 11 application is a device to delay will be turned against the petitioner on costs.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the application is an abuse of the s. 9 forum and whether the tribunal should be approached instead.'],
      arguments: [
        {
          h: 'The petitioner seeks security for its own claim through the back door',
          t: 'The guarantee is the respondent\u2019s security, not the petitioner\u2019s fund. To restrain encashment is not to preserve the subject matter; it is to transfer the bargaining position to the party in breach, pending an award that may never come in its favour.',
        },
        {
          h: 'The s. 11 application has been filed and the tribunal can act within weeks',
          t: 'Section 9 is not a parallel track to arbitration. Once the petitioner has moved for appointment, the urgency it asserts is of its own making.',
        },
      ],
      risks: ['The court will not lightly accept that this Court\u2019s jurisdiction is displaced before constitution — be precise about the sequence of dates.'],
      notes: [],
    },
    judge: {
      issues: [
        'Whether the three-fold test for interim measures is satisfied and whether the relief is capable of being reversed.',
        'Whether the Court should impose conditions — counter-guarantee, undertaking, costs in the cause.',
      ],
      concerns: ['Interim measures under s. 9 must not become a substitute for the award.'],
      questions: [
        'What is the urgency that could not await the tribunal?',
        'If I restrain encashment, what security do you offer in return?',
        'Which limb of s. 9(1) are you invoking — preservation, securing the amount, or restraint?',
      ],
    },
    procedure: {
      notes: [
        'Section 9(3) disclosure of all court proceedings must be on affidavit; suppression is a ground for vacating relief.',
        'Section 12A pre-institution mediation under the Commercial Courts Act, 2015 is mandatory save where urgent relief is sought, in which case the plaint must record the urgency.',
        'The application is ordinarily decided on affidavit; oral evidence is permitted sparingly.',
      ],
    },
    witness: { notes: ['The commercial court will expect the deponent to speak the numbers in the statement of claim, precisely.'] },
  },

  /* ------------------------------------------------------- bank guarantee */
  {
    id: 'guarantee',
    domain: ['application', 'suit'],
    label: 'Bank guarantee & fraud exception',
    test: /bank guarantee|guarantee|encash|invocat|irrevocable|unconditional|first demand|counter[- ]guarantee|letter of credit|security/i,
    weight: 7,
    petitioner: {
      issues: ['Whether the invocation falls within the narrow exception of egregious fraud or irretrievable injustice.'],
      arguments: [
        {
          h: 'The exception is narrow, but the record meets it',
          t: 'Interference is permitted where the beneficiary obtains payment by fraud of an egregious nature, where the invocation is not in accordance with the terms of the guarantee, or where irretrievable injustice of an exceptional character would follow. The invocation letter recites a ground — delay — that the record attributes to the respondent\u2019s own late drawings.',
        },
        {
          h: 'Irretrievable injustice is established on the numbers',
          t: 'The petitioner\u2019s counter-claim is \u20b95.40 crore against a guarantee of \u20b93.20 crore. If the guarantee is encashed and the award later finds the termination wrongful, the sums recovered would not be recoverable from a beneficiary that is not a bank; that asymmetry is precisely what the second exception addresses.',
        },
      ],
      risks: [
        'The settled rule is that a mere allegation of breach is not fraud. Frame the case as a special equity, not as a contract dispute.',
        'Any admission that the guarantee is payable "on demand" without demur must be met with the terms of the invocation, not with equity.',
      ],
      notes: [],
    },
    respondent: {
      issues: ['Whether the beneficiary\u2019s assertion of breach is disentitled to payment under the guarantee.'],
      arguments: [
        {
          h: 'The Court does not sit in appeal over the beneficiary\u2019s assertion',
          t: 'Where a guarantee is unconditional and payable on demand, the bank must pay on the beneficiary\u2019s demand without demur; the reasons for the demand are for the arbitration. To look behind the demand is to rewrite the instrument.',
        },
        {
          h: 'Fraud must be pleaded and proved in the invocation itself',
          t: 'There is no allegation of forgery or of a fraudulent representation in the invocation. At highest, the petitioner alleges that the respondent is wrong on the facts of delay. A dispute about delay is a dispute under the contract, not fraud in the guarantee.',
        },
      ],
      risks: ['The invocation letter must be shown to be strictly in terms of the guarantee; any variance in the demand is a real vulnerability.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the record discloses fraud of an egregious nature, or a special equity of the kind recognised in Himadri Chemicals.'],
      concerns: ['The Court balances the beneficiary\u2019s right to payment against the certainty of the bancor instrument.'],
      questions: [
        'What precisely is the fraud? Not breach — fraud.',
        'Is the invocation in terms of the guarantee? Take me to the clause.',
        'Would a direction to keep the guarantee alive, with an undertaking, meet the ends of justice without touching the bank\u2019s obligation?',
      ],
    },
    procedure: {
      notes: [
        'The bank should be impleaded or, at the least, put to notice before any restraint is granted.',
        'Any injunction against the bank must be limited by its terms and must not restrain it from honouring an order of a competent court.',
      ],
    },
    witness: { notes: ['The signatory must account for the counter-guarantee and its readiness to be furnished.'] },
  },

  /* -------------------------------------------------------- contract/delay */
  {
    id: 'contract',
    domain: ['application', 'suit'],
    label: 'Breach, causation & extension of time',
    test: /breach|terminat|delay|extension of time|eot|force majeure|notice|termination|penalt|liquidated damages|clause|agreement|contract/i,
    weight: 6,
    petitioner: {
      issues: ['Whether the delay is attributable to the respondent and whether time was at large.'],
      arguments: [
        {
          h: 'The programme failed at the respondent\u2019s end',
          t: 'The drawings due in December 2024 were released in March 2025; site handover was completed only in December 2024, five months after the contractual date. A party cannot rely on the failure of a condition it was obliged to fulfil in order to found a right of termination.',
        },
        {
          h: 'Unilateral termination without deciding the extension application is vitiated',
          t: 'The subcontract makes the extension application a condition precedent to any levy of delay damages. Two applications remain undecided while termination rests on the very delay those applications address. The decision is thus taken without considering the material that bears on it.',
        },
      ],
      risks: ['Causation must be demonstrated on the programme; a narrative of events is not a critical path analysis.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the delay was concurrent or attributable to the petitioner\u2019s own mobilisation.'],
      arguments: [
        {
          h: 'The petitioner accepted the site and never asserted prevention',
          t: 'The site handover minutes of 27.02.2024 record acceptance without reservation, and no notice of prevention was issued within the contractual period. The extension applications were conditional and unsubstantiated by any programme analysis.',
        },
      ],
      risks: ['Inaction on the EOT applications is indefensible on its own terms — do not attempt to defend it; argue prejudice instead.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the termination is founded on a breach capable of being cured, and what follows for the security.'],
      concerns: ['The Court will not adjudicate the contract at an interlocutory stage; it will ask whether the guarantee is a separate obligation.'],
      questions: [
        'Is your case that termination is void, or merely that it is wrongful?',
        'Does the validity of the invocation depend on the validity of the termination?',
      ],
    },
    procedure: {
      notes: ['Section 9 relief and the s. 34 challenge must be kept in separate fora; do not ask the court to pre-empt the tribunal.'],
    },
    witness: { notes: ['Be ready for the dates: handover, drawings, EOT applications, notices, termination, invocation.'] },
  },

  /* ------------------------------------------------------------- injunction */
  {
    id: 'injunction',
    domain: ['suit', 'application'],
    label: 'Three-fold injunction test',
    test: /injunction|prima facie|balance of convenience|irreparable|status quo|order xxxix|o\. ?39|interim/i,
    weight: 7,
    petitioner: {
      issues: ['Whether a prima facie case, balance of convenience and irreparable injury are made out.'],
      arguments: [
        {
          h: 'All three limbs fall the petitioner\u2019s way',
          t: 'There is a prima facie case on the title documents, the balance of convenience lies with the party in possession because the defendant\u2019s use would alter the subject matter irreversibly, and an injury to possession is by definition not remediable in damages. The court\u2019s function at this stage is to preserve the thing in dispute, not to decide it.',
        },
        {
          h: 'Possession itself is a protected interest',
          t: 'Even a trespasser in settled possession cannot be dispossessed without due process. Where possession is coupled with a document of title, the case for preservation is at its strongest.',
        },
      ],
      risks: ['Never overstate the prima facie case as a probability; the Bench will mark you down for it.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the petitioner\u2019s prima facie case rests on documents whose execution is denied.'],
      arguments: [
        {
          h: 'A disputed document cannot found an interlocutory finding',
          t: 'Where execution is denied and the document is not proved, the Court cannot hold a prima facie case on the strength of that document alone. The proper course is to maintain the status quo as on the date of the suit, which the defendant has not disturbed.',
        },
        {
          h: 'The balance of convenience lies with the recorded owner in the municipal register',
          t: 'The register has been mutated in the defendant\u2019s favour after notice. Where the record discloses title in the defendant, an injunction would disturb the very state of affairs the records reflect.',
        },
      ],
      risks: ['Any physical act of dispossession after the suit will destroy the balance of convenience argument entirely.'],
      notes: [],
    },
    judge: {
      issues: ['Whether an injunction is necessary to preserve the subject matter and what the status quo date should be.'],
      concerns: ['The Court decides on affidavits, and conflicting affidavits make findings of fact unsafe.'],
      questions: [
        'What is the status quo you ask me to preserve, and as on what date?',
        'Is any document of title denied? Has its execution been proved?',
        'If I order status quo instead of injunction, is that acceptable to you?',
      ],
    },
    procedure: {
      notes: [
        'Where relief is granted ex parte in a suit, Order XXXIX rule 3 requires reasons on the order and service within a week; an application under rule 4 to vacate must then be disposed of within thirty days.',
        'In an arbitration application the same discipline is applied through a short returnable date and a reasoned order, and the Court will ask what security the applicant offers in the meantime.',
      ],
    },
    witness: { notes: ['The witness should be able to speak to who is physically in possession, room by room.'] },
  },

  /* ---------------------------------------------------------------- title */
  {
    id: 'title',
    domain: ['suit'],
    label: 'Title & possession',
    test: /title|ownership|owner|sale deed|conveyance|heir|inherit|ancestral|possession|dispossess|plaint|suit property|plot|house|land/i,
    weight: 7,
    petitioner: {
      issues: ['Whether the plaintiff has proved title and, if possession is settled, whether a declaration is necessary at all.'],
      arguments: [
        {
          h: 'The title chain is unbroken from 1978 to the present',
          t: 'The plaintiff produces the original sale deed of 1978, the death certificate of the recorded owner, the tax records and the electricity records. Succession to an intestate owner is not a matter of conveyance; no deed is required to establish the heirs\u2019 title.',
        },
        {
          h: 'A sale by a person with no title conveys nothing',
          t: 'Nemo dat quod non habet. The 2024 deed was executed by a son who had, at highest, a general power of attorney which has been neither produced nor proved. A conveyance by a person who does not hold title is void and confers no interest on the defendant.',
        },
      ],
      risks: ['Proof of the 1978 deed requires an attesting witness or an admission; the original alone is not proof of execution.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the plaintiff\u2019s title, though documented, is displaced by long possession and an agreement to sell.'],
      arguments: [
        {
          h: 'The plaintiff must recover on the strength of her own title, not the weakness of the defendant\u2019s',
          t: 'The plaintiff in a title suit must succeed on the strength of her own case. The moment the plaint admits a competing instrument and a mutation in the defendant\u2019s favour, the burden on the plaintiff is not discharged by production of a four-decade-old deed.',
        },
        {
          h: 'Possession since 1994 is a complete defence to the relief of injunction',
          t: 'A person in long and settled possession cannot be removed except by due process. The injunction sought is, in substance, an order for dispossession without a decree for possession — a relief the plaint does not pray for.',
        },
      ],
      risks: ['A plea of adverse possession is inconsistent with an agreement to sell; elect one and defend it.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the plaintiff is required to pray for possession, and whether the relief of declaration is properly valued.'],
      concerns: ['A declaration with consequential injunction is maintainable only where possession is with the plaintiff.'],
      questions: [
        'Do you claim to be in possession? If the defendant is in possession, is a bare injunction competent?',
        'What is the valuation of the suit and on what basis has the court fee been computed?',
      ],
    },
    procedure: { notes: ['Suit valuation and court fee are jurisdictional; a defect in valuation must be cured before framing of issues.'] },
    witness: { notes: ['Possession is proved by conduct and by records — tax, electricity, tenancy, neighbours.'] },
  },

  /* --------------------------------------------------- adverse possession */
  {
    id: 'adverse',
    domain: ['suit'],
    label: 'Adverse possession',
    test: /adverse possession|hostile|open and peaceful|continuous possession|twelve years|animus|prescription/i,
    weight: 6,
    petitioner: {
      issues: ['Whether the defendant\u2019s plea of adverse possession is sufficiently specific to go to trial.'],
      arguments: [
        {
          h: 'The plea is a bare assertion without the necessary particulars',
          t: 'A plea of adverse possession must state the date from which possession became adverse, its nature, and the fact that it was open, continuous and hostile to the knowledge of the true owner. A general statement of possession "since 1994" in a written statement is not a plea at all.',
        },
        {
          h: 'The plea is self-destructive when read with the agreement to sell',
          t: 'A person who claims under an agreement to sell acknowledges the title of the vendor. He cannot simultaneously assert that he has held the property adversely to that very vendor. The two pleas are mutually destructive and the written statement must elect.',
        },
      ],
      risks: ['Do not argue that adverse possession is abolished — argue that the plea fails on its own particulars.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the defendant has perfected title by twelve years of hostile possession.'],
      arguments: [
        {
          h: 'Possession was open, continuous and to the knowledge of the owner',
          t: 'The defendant has been in occupation of the rear portion since 1994, has paid municipal dues, and the plaintiff\u2019s own witness admits visiting the premises for years without objection. Onus lies on the defendant, and it is discharged by the documentary trail of tax and utility records.',
        },
      ],
      risks: ['No mutation in the defendant\u2019s name before 2026 weakens the "open" element; the Bench will press it.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the plea is pleaded with the requisite specificity and whether the onus has been discharged.'],
      concerns: ['Adverse possession must be proved strictly; a plea of permissive occupation defeats it.'],
      questions: [
        'From what exact date did your possession become hostile, and what overt act accompanied it?',
        'How do you reconcile the agreement of 2009 with a plea that runs from 1994?',
      ],
    },
    procedure: { notes: ['A plea raised for the first time in argument, without amendment, cannot be entertained.'] },
    witness: { notes: ['Ask the deponent what act of ownership was asserted, and in whose presence.'] },
  },

  /* ------------------------------------------------------------ registration */
  {
    id: 'registration',
    domain: ['suit', 'application'],
    label: 'Registration & stamping',
    test: /registration|register(ed|ing)?|registrar|stamp|unregistered|notar|power of attorney|attest|impound/i,
    weight: 5,
    petitioner: {
      issues: ['Whether the unregistered instrument can be looked at for any purpose.'],
      arguments: [
        {
          h: 'An unregistered agreement to sell conveys no right in immovable property',
          t: 'Section 17 of the Registration Act requires registration of any instrument creating, declaring, assigning, limiting or extinguishing a right in immovable property. An unregistered agreement confers no title and is inadmissible to prove an interest; at highest it may be received for a collateral purpose, and never to prove the transaction itself.',
        },
      ],
      risks: ['Concede admissibility for the collateral purpose of explaining possession; fight its use as title.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the defendant\u2019s possession is explained by a transaction that need not be registered.'],
      arguments: [
        {
          h: 'A power of attorney and an agreement to sell are not compulsorily registrable',
          t: 'The instrument relied upon creates no right in immovable property of its own force. It explains possession and payment, and for that collateral purpose the bar in s. 49 does not operate.',
        },
      ],
      risks: ['An unregistered deed cannot be used to establish "part performance" under s. 53A without the requisite possession.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the documents fall within s. 17 and, if unstamped, whether they must be impounded.'],
      concerns: ['The Court must direct impounding of an insufficiently stamped instrument before it is marked.'],
      questions: [
        'Is this instrument stamped and registered? If not, on what basis is it before me?',
        'For what collateral purpose do you tender it?',
      ],
    },
    procedure: {
      notes: [
        'Insufficiently stamped instruments are impounded under the stamp law and referred to the Collector before use.',
        'Certified copies from the Sub-Registrar are admissible subject to the mode of proof under the Bharatiya Sakshya Adhiniyam, 2023.',
      ],
    },
    witness: { notes: ['A Sub-Registrar\u2019s clerk can prove the registration endorsements — but not execution.'] },
  },

  /* ---------------------------------------------------------------- burden */
  {
    id: 'burden',
    label: 'Onus & standard of proof',
    test: /burden of proof|onus|standard of proof|beyond reasonable doubt|preponderance|presumption|shift(ing)? (the )?burden/i,
    weight: 4,
    petitioner: {
      issues: ['Whether the onus lies on the petitioner and whether it has been discharged on the material filed.'],
      arguments: [
        {
          h: 'The onus lies where the statute places it, and it has been met',
          t: 'The burden of establishing a restriction on a fundamental right lies on the State. The petitioner has demonstrated the operation of the provision on her; the constitutional justification is for the State, and no material has been placed before the Court to discharge it.',
        },
      ],
      risks: [], notes: [],
    },
    respondent: {
      issues: ['Whether the petitioner has proved the foundational fact that brings the right into play.'],
      arguments: [
        {
          h: 'The foundational fact itself is unproved',
          t: 'Before any question of justification arises, the petitioner must show that the impugned action was taken against her and in consequence of the provision. The record shows an FIR but no order of refusal by the sanctioning authority.',
        },
      ],
      risks: [], notes: [],
    },
    judge: {
      issues: ['Whether the shifting onus has been correctly identified by both sides.'],
      concerns: ['Counsel frequently conflate the persuasive and the evidential burden.'],
      questions: ['On whom does the onus lie at this stage, and what is the standard?'],
    },
    procedure: { notes: ['The issues framed at the first hearing fix the onus; argue to the issues, not around them.'] },
    witness: { notes: ['An answer that "the records will show" is not evidence.'] },
  },


  /* ------------------------------------------------------- service & Art. 16 */
  {
    id: 'service',
    domain: ['writ'],
    label: 'Public employment & eligibility',
    test: /article 16|art\. 16|public employment|recruit|candidature|eligib|age limit|seniority|promotion|selection|merit list|service rules|appointment|advertis/i,
    weight: 6,
    petitioner: {
      issues: [
        'Whether the eligibility criterion applied was the one in force at the date of the advertisement.',
        'Whether the authority was competent to reject the candidature in the manner it did.',
      ],
      arguments: [
        {
          h: 'The rules of the game cannot be changed after the game has begun',
          t: 'The eligibility of a candidate is judged against the advertisement and the rules in force on the cut-off date. An authority that applies a standard it has not published, or a rule brought into force later, has denied the candidate the equality of opportunity that Art. 16 guarantees.',
        },
        {
          h: 'The order is unreasoned and therefore unreviewable',
          t: 'A one-line rejection tells the candidate nothing and tells the Court less. Where the consequence is exclusion from public employment, the authority must record why the candidate falls outside the advertisement.',
        },
      ],
      risks: [
        'The Court will not sit in appeal over selection; confine yourself to legality and process, not to the merits of the candidate.',
        'Produce the advertisement itself. An argument about eligibility without the clause is an argument about nothing.',
      ],
      notes: [],
    },
    respondent: {
      issues: [
        'Whether the prescription of eligibility is a matter of executive policy beyond judicial review.',
        'Whether the rejection was passed by an officer competent to pass it under the relevant rules.',
      ],
      arguments: [
        {
          h: 'The prescription of age and eligibility is a policy choice',
          t: 'The State is entitled to fix the age band for entry into service and the choice is not to be disturbed unless it is patently arbitrary. The petitioner fell outside the band on the notified cut-off date, and no relaxation clause was notified.',
        },
        {
          h: 'Short reasons do not make an order void',
          t: 'An order need not be a judgment. Reasons may be short and may be gathered from the file, and the file will be produced if the Court calls for it.',
        },
      ],
      risks: ['If the file discloses no note at all, the "reasons from the record" answer collapses. Read the file before you rely on it.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the eligibility criterion was notified before the process began, and by what authority.'],
      concerns: ['An appointment made or refused contrary to the advertised terms is vulnerable on the ground of arbitrariness alone.'],
      questions: [
        'What is the rule in force on the cut-off date, and where is it produced?',
        'Show me the clause of the advertisement you rely on. Read it to me.',
        'Which officer passed the order, and under which provision?',
      ],
    },
    procedure: {
      notes: [
        'The State must produce the original service record and the advertisement along with the counter-affidavit.',
        'Any subsequent order granting relaxation after the process began should be disclosed by the respondent.',
      ],
    },
    witness: { notes: ['The recruitment officer speaks to the rule and the file — not to what the Board thought was fair.'] },
  },

  /* ------------------------------------------------------ natural justice */
  {
    id: 'justice',
    domain: ['writ', 'suit', 'criminal'],
    label: 'Natural justice & reasoned orders',
    test: /natural justice|audi alteram|opportunity of hearing|reasoned order|speaking order|non[- ]speaking|unreasoned|show cause|principles of natural justice|heard before/i,
    weight: 5,
    petitioner: {
      issues: ['Whether the order was passed without notice, without hearing, or without reasons.'],
      arguments: [
        {
          h: 'An opportunity to be heard is not a formality to be recorded and forgotten',
          t: 'Where a decision visits a civil consequence on a person, the minimum content of fairness is notice of the case, an opportunity to answer it, and a decision taken after that answer has been considered. A hearing that could not have changed the outcome is still a hearing the law requires.',
        },
        {
          h: 'An unreasoned order is not a reasoned order with the reasons omitted',
          t: 'Reasons are the link between the material and the conclusion. Without them there is nothing for the Court to review, and the affected party has no way of knowing whether his answer was considered at all.',
        },
      ],
      risks: ['Cure by a later, better order is often attempted by the State — deal with it before the Bench does.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether the requirements of natural justice were met in substance.'],
      arguments: [
        {
          h: 'Natural justice is flexible, not a straightjacket',
          t: 'The content of fairness varies with the forum, the subject matter and the urgency. Where a full record and an appeal were available, a shorter procedure before the primary authority does not vitiate the decision.',
        },
      ],
      risks: ['Arguing "no prejudice" invites the Court to look at the merits, which is not where the State wants the case.'],
      notes: [],
    },
    judge: {
      issues: ['Whether the impugned order discloses the application of mind that the statute requires.'],
      concerns: ['The file is the test: if the noting shows no consideration of the answer, the order does not survive.'],
      questions: [
        'Was the petitioner heard before this order was passed?',
        'Do the reasons appear on the face of the order, or only in the affidavit filed in this Court?',
        'If the order is set aside, what happens to the process?',
      ],
    },
    procedure: {
      notes: [
        'Call for the original office file where the order is challenged for want of reasons; the file is the best evidence of application of mind.',
        'A post-decisional hearing is not a substitute for a pre-decisional one, and the State must be asked to say which it claims.',
      ],
    },
    witness: { notes: ['The deponent should be asked to open the file at the relevant noting and read it aloud.'] },
  },

  /* --------------------------------------------------------------- interim */
  {
    id: 'urgency',
    label: 'Urgency, service & interim protection',
    test: /urgent|urgency|ex parte|served|notice|status quo|interim protection|protection of/i,
    weight: 4,
    petitioner: {
      issues: ['Whether the urgency justifies an order before the opposite side is heard.'],
      arguments: [
        {
          h: 'The urgency is objective and dated',
          t: 'The bank has been called upon to pay within seven days by a communication dated 21.10.2026. Once paid, the sum leaves the petitioner\u2019s reach and the arbitration becomes academic. Urgency of that character is not a matter of convenience.',
        },
      ],
      risks: ['Relief granted ex parte must be capable of being undone; offer an undertaking to compensate.'],
      notes: [],
    },
    respondent: {
      issues: ['Whether an order was obtained without disclosure of material facts.'],
      arguments: [
        {
          h: 'The application suppresses the reconciliation meeting fixed for 24.10.2026',
          t: 'The petitioner approached this Court on a picture it knew to be incomplete. A party seeking extraordinary relief owes the Court a duty of full and frank disclosure; suppression of a material fact is by itself a ground to vacate.',
        },
      ],
      risks: [],
      notes: [],
    },
    judge: {
      issues: ['Whether service can be dispensed with and what protection the order must carry.'],
      concerns: ['Any ex parte order must record reasons and be returnable within a fixed period.'],
      questions: ['Has the respondent been served?', 'What undertaking are you offering as to damages?'],
    },
    procedure: {
      notes: [
        'Affidavit of urgency to state the facts constituting urgency, not conclusions.',
        'Service by email or courier may be permitted where the opposite party\u2019s address is on record; proof must follow.',
      ],
    },
    witness: { notes: [] },
  },
]

export const ALL_LENSES = [...BASE_LENSES, ...LENSES]
