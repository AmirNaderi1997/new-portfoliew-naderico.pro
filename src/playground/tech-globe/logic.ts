export function spherePosition(
  index: number,
  count: number,
  distance = 2.35,
): [number, number, number] {
  const y = 1 - (2 * (index + 0.5)) / count;
  const radius = Math.sqrt(1 - y * y);
  const angle = index * Math.PI * (3 - Math.sqrt(5));
  return [
    Math.cos(angle) * radius * distance,
    y * distance,
    Math.sin(angle) * radius * distance,
  ];
}
