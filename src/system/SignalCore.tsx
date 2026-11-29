import { useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Bloom, EffectComposer } from '@react-three/postprocessing';
import * as THREE from 'three';

/**
 * The hero's "signal core": a Fibonacci sphere of points that breathes, leans toward
 * the pointer and is pushed away where the pointer touches it, around a slow wireframe
 * core. One draw call for the field, one for the core, one for the orbit ring.
 *
 * Loaded lazily by HeroVisual only on capable devices; never part of the entry chunk.
 */

export type SignalPalette = { signal: string; heat: string; ice: string };

const vertex = /* glsl */ `
  uniform float uTime;
  uniform vec3 uPointer;
  uniform float uPointerForce;
  uniform float uSize;
  uniform float uPixelRatio;
  attribute float aSeed;
  varying float vGlow;
  varying float vMix;

  void main() {
    vec3 p = position;
    vec3 n = normalize(position);
    float wave = sin(uTime * 0.9 + aSeed * 6.2831) * 0.035
               + sin(uTime * 0.45 + p.y * 3.0 + aSeed) * 0.05;
    p += n * wave;
    vec4 world = modelMatrix * vec4(p, 1.0);
    vec3 toPoint = world.xyz - uPointer;
    float d = length(toPoint);
    float push = smoothstep(1.1, 0.0, d) * uPointerForce;
    world.xyz += normalize(toPoint + 1e-4) * push * 0.42;
    vGlow = 0.45 + push * 1.6 + wave * 4.0;
    vMix = clamp(0.5 + n.y * 0.5 + push, 0.0, 1.0);
    vec4 view = viewMatrix * world;
    gl_Position = projectionMatrix * view;
    gl_PointSize = uSize * uPixelRatio * (0.65 + aSeed * 0.7) * (1.0 / -view.z);
  }
`;

const fragment = /* glsl */ `
  uniform vec3 uSignal;
  uniform vec3 uIce;
  uniform vec3 uHeat;
  varying float vGlow;
  varying float vMix;

  void main() {
    vec2 c = gl_PointCoord - 0.5;
    float r = length(c);
    if (r > 0.5) discard;
    float alpha = smoothstep(0.5, 0.0, r);
    vec3 base = mix(uIce, uSignal, vMix);
    vec3 color = mix(base, uHeat, clamp(vGlow - 1.1, 0.0, 1.0));
    gl_FragColor = vec4(color * (0.7 + vGlow * 0.5), alpha * clamp(vGlow, 0.25, 1.0));
  }
`;

const fibonacciSphere = (count: number, radius: number) => {
  const positions = new Float32Array(count * 3);
  const seeds = new Float32Array(count);
  const golden = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < count; i += 1) {
    const y = 1 - (i / (count - 1)) * 2;
    const ring = Math.sqrt(1 - y * y);
    const theta = golden * i;
    positions[i * 3] = Math.cos(theta) * ring * radius;
    positions[i * 3 + 1] = y * radius;
    positions[i * 3 + 2] = Math.sin(theta) * ring * radius;
    const seed = (Math.sin(i * 12.9898) * 43758.5453) % 1;
    seeds[i] = seed < 0 ? seed + 1 : seed;
  }
  return { positions, seeds };
};

const PointField = ({ palette, count }: { palette: SignalPalette; count: number }) => {
  const group = useRef<THREE.Group>(null);
  const material = useRef<THREE.ShaderMaterial>(null);
  const { viewport, gl } = useThree();
  const { positions, seeds } = useMemo(() => fibonacciSphere(count, 1.55), [count]);
  // Initial values only; every later change goes through the material ref.
  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uPointer: { value: new THREE.Vector3(99, 99, 99) },
      uPointerForce: { value: 0 },
      uSize: { value: 26 },
      uPixelRatio: { value: Math.min(gl.getPixelRatio(), 1.5) },
      uSignal: { value: new THREE.Color(palette.signal) },
      uIce: { value: new THREE.Color(palette.ice) },
      uHeat: { value: new THREE.Color(palette.heat) },
    }),
    // The palette is applied every frame below, so the uniforms object stays stable.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [gl],
  );

  useFrame((state, delta) => {
    const g = group.current;
    const u = material.current?.uniforms;
    if (!g || !u?.uTime || !u.uPointer || !u.uPointerForce) return;
    u.uTime.value += delta;
    (u.uSignal?.value as THREE.Color | undefined)?.set(palette.signal);
    (u.uIce?.value as THREE.Color | undefined)?.set(palette.ice);
    (u.uHeat?.value as THREE.Color | undefined)?.set(palette.heat);
    const { x, y } = state.pointer;
    const inside = Math.abs(x) < 1 && Math.abs(y) < 1;
    // A slow idle spin, plus a lean toward the pointer.
    g.rotation.y += delta * (0.08 + x * 0.12);
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, -y * 0.35, 3, delta);
    g.rotation.z = THREE.MathUtils.damp(g.rotation.z, x * 0.12, 3, delta);
    (u.uPointer.value as THREE.Vector3).set(
      (x * viewport.width) / 2,
      (y * viewport.height) / 2,
      1.1,
    );
    u.uPointerForce.value = THREE.MathUtils.damp(
      u.uPointerForce.value as number,
      inside ? 1 : 0,
      4,
      delta,
    );
  });

  return (
    <group ref={group}>
      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[positions, 3]} />
          <bufferAttribute attach="attributes-aSeed" args={[seeds, 1]} />
        </bufferGeometry>
        <shaderMaterial
          ref={material}
          vertexShader={vertex}
          fragmentShader={fragment}
          uniforms={uniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </points>
      <Core palette={palette} />
    </group>
  );
};

const Core = ({ palette }: { palette: SignalPalette }) => {
  const mesh = useRef<THREE.LineSegments>(null);
  const geometry = useMemo(
    () => new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(0.62, 1)),
    [],
  );
  useFrame((_, delta) => {
    if (!mesh.current) return;
    mesh.current.rotation.x -= delta * 0.18;
    mesh.current.rotation.y += delta * 0.24;
  });
  return (
    <lineSegments ref={mesh} geometry={geometry}>
      <lineBasicMaterial color={palette.signal} transparent opacity={0.55} />
    </lineSegments>
  );
};

const Orbit = ({ palette }: { palette: SignalPalette }) => {
  const ring = useRef<THREE.Points>(null);
  const positions = useMemo(() => {
    const count = 180;
    const out = new Float32Array(count * 3);
    for (let i = 0; i < count; i += 1) {
      const a = (i / count) * Math.PI * 2;
      out[i * 3] = Math.cos(a) * 2.25;
      out[i * 3 + 1] = Math.sin(a * 3) * 0.04;
      out[i * 3 + 2] = Math.sin(a) * 2.25;
    }
    return out;
  }, []);
  useFrame((_, delta) => {
    if (ring.current) ring.current.rotation.y -= delta * 0.12;
  });
  return (
    <points ref={ring} rotation={[0.42, 0, 0.18]}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial
        color={palette.heat}
        size={0.028}
        sizeAttenuation
        transparent
        opacity={0.8}
        depthWrite={false}
      />
    </points>
  );
};

type SignalCoreProps = {
  palette: SignalPalette;
  /** False pauses the render loop (off-screen or hidden tab). */
  active: boolean;
  /** Light theme draws on a pale page, where additive bloom washes out. */
  light: boolean;
  onReady?: () => void;
};

export default function SignalCore({ palette, active, light, onReady }: SignalCoreProps) {
  const dense = typeof window !== 'undefined' && window.innerWidth >= 900;
  return (
    <Canvas
      dpr={[1, 1.5]}
      frameloop={active ? 'always' : 'never'}
      camera={{ position: [0, 0, 5.4], fov: 42 }}
      gl={{ antialias: false, alpha: true, powerPreference: 'high-performance' }}
      onCreated={() => onReady?.()}
      aria-hidden="true"
    >
      <PointField palette={palette} count={dense ? 2600 : 1400} />
      <Orbit palette={palette} />
      {!light && (
        <EffectComposer multisampling={0}>
          <Bloom
            intensity={0.85}
            luminanceThreshold={0.15}
            luminanceSmoothing={0.4}
            mipmapBlur
          />
        </EffectComposer>
      )}
    </Canvas>
  );
}
