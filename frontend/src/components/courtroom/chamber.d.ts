export type ChamberShot = "establish" | "advocate" | "bench" | "reverse" | "side" | "plan";

export interface ChamberInputPatch {
  forward?: boolean;
  back?: boolean;
  left?: boolean;
  right?: boolean;
}

export declare class Chamber {
  constructor(canvas: HTMLCanvasElement, options?: { side?: "petitioner" | "respondent" });
  setShot(name: ChamberShot): void;
  setInput(patch: ChamberInputPatch): void;
  setSpeaker(id: string | null): void;
  resize(): void;
  dispose(): void;
}
