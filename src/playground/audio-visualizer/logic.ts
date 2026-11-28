export function amplitudes(samples: Uint8Array): number[] {
  return Array.from(samples, (sample) => sample / 255);
}
