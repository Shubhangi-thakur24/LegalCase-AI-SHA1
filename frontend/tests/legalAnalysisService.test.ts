import { describe, it, expect } from "vitest";
import { buildEnhancedLegalAnalysis } from "../src/services/legalAnalysisService";

describe("buildEnhancedLegalAnalysis", () => {
  it("generates real-time analysis from case data without synthetic fallbacks", () => {
    const caseData = {
      id: "case-123",
      title: "State of U.P. vs. Ramesh Sharma",
      description: "Bail petition under Section 439 CrPC regarding FIR No. 204/2026",
      facts: "The applicant was arrested without Section 41A notice.",
      court: "Allahabad High Court",
      caseNumber: "BAIL-4021-2026",
      petitioner: "Ramesh Sharma",
      respondent: "State of Uttar Pradesh",
    };
    const report = buildEnhancedLegalAnalysis(caseData);
    expect(report.documentTitle).toContain("State of U.P. vs. Ramesh Sharma");
    expect(report.summary).not.toContain("Sarah Thornton");
    expect(report.summary).not.toContain("Meridian Health");
    expect(report.summary).toContain("Ramesh Sharma");
    expect(JSON.stringify(report)).not.toContain("Sarah Thornton");
    expect(JSON.stringify(report)).not.toContain("Meridian Health");
  });

  it("handles civil and commercial cases dynamically without hardcoded employment contract", () => {
    const caseData = {
      id: "case-456",
      title: "TechCorp India Ltd. vs. Alpha Systems Pvt. Ltd.",
      description: "Commercial summary suit for recovery of dues under software development agreement.",
      facts: "Plaintiff delivered software modules on March 15, 2026; invoice remains unpaid.",
      court: "Delhi High Court (Commercial Division)",
      caseNumber: "CS(COMM)-892-2026",
      petitioner: "TechCorp India Ltd.",
      respondent: "Alpha Systems Pvt. Ltd.",
    };
    const report = buildEnhancedLegalAnalysis(caseData);
    expect(report.documentTitle).toContain("TechCorp India Ltd.");
    expect(JSON.stringify(report)).not.toContain("Sarah Thornton");
    expect(JSON.stringify(report)).not.toContain("Meridian Health");
    expect(report.summary).toContain("TechCorp India Ltd.");
  });
});
