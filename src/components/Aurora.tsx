/**
 * The shared backdrop: three slow aurora blooms, a faint dot grid and film grain.
 *
 * Pure CSS on fixed layers, so it costs no JavaScript and no layout. The blooms stop
 * drifting under `prefers-reduced-motion`, and the whole layer is hidden in print.
 */
export const Aurora = () => (
  <div className="aurora" aria-hidden="true" data-print="hide">
    <span className="aurora-bloom aurora-bloom--violet" />
    <span className="aurora-bloom aurora-bloom--teal" />
    <span className="aurora-bloom aurora-bloom--peach" />
    <span className="aurora-grid" />
    <span className="aurora-grain" />
  </div>
);
