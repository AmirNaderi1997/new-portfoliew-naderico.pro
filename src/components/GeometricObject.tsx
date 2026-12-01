type Shape = 'flower' | 'orbit' | 'tiles' | 'spark';

/** Original vector objects; the same visual alphabet connects the portfolio's tiles. */
export const GeometricObject = ({
  shape = 'flower',
  className = '',
}: {
  shape?: Shape;
  className?: string;
}) => (
  <svg
    className={`geometric-object ${className}`}
    viewBox="0 0 200 200"
    fill="none"
    aria-hidden="true"
  >
    {shape === 'flower' ? (
      <>
        {Array.from({ length: 8 }, (_, i) => (
          <ellipse
            key={i}
            cx="100"
            cy="58"
            rx="24"
            ry="49"
            fill="currentColor"
            transform={`rotate(${i * 45} 100 100)`}
          />
        ))}
        <circle cx="100" cy="100" r="25" className="object-center" />
      </>
    ) : shape === 'orbit' ? (
      <>
        <circle cx="100" cy="100" r="35" fill="currentColor" />
        {[0, 60, 120].map((angle) => (
          <ellipse
            key={angle}
            cx="100"
            cy="100"
            rx="88"
            ry="32"
            stroke="currentColor"
            strokeWidth="8"
            transform={`rotate(${angle} 100 100)`}
          />
        ))}
      </>
    ) : shape === 'tiles' ? (
      <>
        <path d="M12 12H94V94H12V12ZM106 106H188V188H106V106Z" fill="currentColor" />
        <path
          d="M106 12A82 82 0 0 1 188 94H106V12ZM12 106H94V188A82 82 0 0 1 12 106Z"
          fill="currentColor"
        />
      </>
    ) : (
      <path
        d="M100 4L119 61L171 29L139 81L196 100L139 119L171 171L119 139L100 196L81 139L29 171L61 119L4 100L61 81L29 29L81 61L100 4Z"
        fill="currentColor"
      />
    )}
  </svg>
);
