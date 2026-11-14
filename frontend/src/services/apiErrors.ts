/**
 * Raised when a capability needs the connected LegalCase service.
 *
 * The local workspace keeps cases and history on the device. Everything
 * that needs the service - the analysis, the chat, legal research - is
 * unavailable there, and the interface says so instead of showing a
 * failure the user cannot act on.
 */
export class NotConnectedError extends Error {
  readonly kind = "not_connected" as const;

  constructor() {
    super("This service is unavailable in the current workspace.");
    this.name = "NotConnectedError";
  }
}
