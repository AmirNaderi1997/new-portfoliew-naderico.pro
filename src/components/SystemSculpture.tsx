import { useEffect, useRef } from 'react';

/** A small, pointer-responsive sculpture. The CSS sphere remains when WebGL is unavailable. */
export const SystemSculpture = () => {
  const host = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const element = host.current;
    if (
      !element ||
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ||
      /jsdom/i.test(navigator.userAgent)
    )
      return;
    let disposed = false;
    let cleanup = () => {};
    void import('three')
      .then((THREE) => {
        if (disposed) return;
        let renderer: InstanceType<typeof THREE.WebGLRenderer>;
        try {
          renderer = new THREE.WebGLRenderer({
            alpha: true,
            antialias: true,
            powerPreference: 'low-power',
          });
        } catch {
          return;
        }
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.6));
        renderer.setClearColor(0x000000, 0);
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
        camera.position.z = 8.5;
        const geometry = new THREE.TorusKnotGeometry(1.25, 0.43, 128, 24, 2, 3);
        const material = new THREE.MeshPhysicalMaterial({
          color: 0x6684fa,
          metalness: 0.22,
          roughness: 0.2,
          clearcoat: 1,
          clearcoatRoughness: 0.15,
        });
        const knot = new THREE.Mesh(geometry, material);
        knot.rotation.set(0.4, 0.3, -0.3);
        scene.add(knot);
        scene.add(new THREE.HemisphereLight(0xdce7ff, 0x302345, 3));
        const key = new THREE.DirectionalLight(0xffffff, 6);
        key.position.set(-3, 4, 5);
        scene.add(key);
        const rim = new THREE.DirectionalLight(0xffb78f, 5);
        rim.position.set(4, -1, 2);
        scene.add(rim);
        element.appendChild(renderer.domElement);
        element.classList.add('sculpture--ready');
        const render = () => renderer.render(scene, camera);
        const resize = new ResizeObserver(() => {
          const { width, height } = element.getBoundingClientRect();
          if (!width || !height) return;
          renderer.setSize(width, height);
          camera.aspect = width / height;
          camera.updateProjectionMatrix();
          render();
        });
        resize.observe(element);
        const move = (event: PointerEvent) => {
          const rect = element.getBoundingClientRect();
          knot.rotation.y = 0.3 + ((event.clientX - rect.left) / rect.width - 0.5) * 0.8;
          knot.rotation.x = 0.4 + ((event.clientY - rect.top) / rect.height - 0.5) * 0.5;
          render();
        };
        const reset = () => {
          knot.rotation.set(0.4, 0.3, -0.3);
          render();
        };
        element.addEventListener('pointermove', move);
        element.addEventListener('pointerleave', reset);
        render();
        cleanup = () => {
          resize.disconnect();
          element.removeEventListener('pointermove', move);
          element.removeEventListener('pointerleave', reset);
          geometry.dispose();
          material.dispose();
          renderer.dispose();
          renderer.domElement.remove();
          element.classList.remove('sculpture--ready');
        };
      })
      .catch(() => {});
    return () => {
      disposed = true;
      cleanup();
    };
  }, []);
  return (
    <div className="system-sculpture" ref={host} aria-hidden="true">
      <div className="sculpture-fallback" />
    </div>
  );
};
