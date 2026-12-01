export function acceptCaseSuggestion(currentValue: string | undefined, suggestedValue: string | null | undefined): string | null {
  const suggestion = suggestedValue?.trim();
  if (!suggestion || currentValue?.trim()) return null;
  return suggestion;
}

export function canRequestCaseDraft(sourceText: string, loading: boolean, caseCreated: boolean): boolean {
  return sourceText.trim().length >= 20 && !loading && !caseCreated;
}

export function canSaveCaseWithSuggestions(hasAcceptedSuggestions: boolean, confirmed: boolean): boolean {
  return !hasAcceptedSuggestions || confirmed;
}
