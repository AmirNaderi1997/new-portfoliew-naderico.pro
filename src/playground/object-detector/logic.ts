export function scaleBox(
  box: [number, number, number, number],
  videoWidth: number,
  displayedWidth: number,
): [number, number, number, number] {
  const scale = displayedWidth / videoWidth;
  return box.map((value) => value * scale) as [number, number, number, number];
}
