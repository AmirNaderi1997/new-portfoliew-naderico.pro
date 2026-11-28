import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';

import { uniqueSkillNames } from '../../content/skills';
import { allProjects } from '../../content/projects';
import { useLanguage } from '../../i18n/useLanguage';
import { spherePosition } from './logic';

const globeSkills = uniqueSkillNames.filter(
  (_, index) => index % Math.ceil(uniqueSkillNames.length / 28) === 0,
);

function labelSprite(name: string): THREE.Sprite {
  const canvas = document.createElement('canvas');
  canvas.width = 288;
  canvas.height = 72;
  const ctx = canvas.getContext('2d')!;
  ctx.shadowColor = 'rgba(45, 212, 191, 0.38)';
  ctx.shadowBlur = 14;
  ctx.fillStyle = 'rgba(7, 20, 27, 0.94)';
  ctx.beginPath();
  ctx.roundRect(6, 6, 276, 60, 18);
  ctx.fill();
  ctx.shadowBlur = 0;
  ctx.strokeStyle = 'rgba(94, 234, 212, 0.72)';
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.font = '600 22px sans-serif';
  ctx.fillStyle = '#f3faf8';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(name.length > 21 ? `${name.slice(0, 20)}…` : name, 144, 36, 252);
  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: new THREE.CanvasTexture(canvas),
      transparent: true,
      depthWrite: false,
    }),
  );
  sprite.scale.set(1.68, 0.42, 1);
  sprite.userData.skill = name;
  return sprite;
}

export default function TechGlobe() {
  const { language, t } = useLanguage();
  const mountRef = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
    camera.position.z = 8.2;
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    mount.appendChild(renderer.domElement);

    const starPositions = new Float32Array(280 * 3);
    for (let index = 0; index < 280; index += 1) {
      starPositions[index * 3] = (Math.random() - 0.5) * 15;
      starPositions[index * 3 + 1] = (Math.random() - 0.5) * 12;
      starPositions[index * 3 + 2] = -2 - Math.random() * 10;
    }
    const starGeometry = new THREE.BufferGeometry();
    starGeometry.setAttribute('position', new THREE.BufferAttribute(starPositions, 3));
    const stars = new THREE.Points(
      starGeometry,
      new THREE.PointsMaterial({
        color: 0x9bd8e0,
        size: 0.035,
        transparent: true,
        opacity: 0.48,
        sizeAttenuation: true,
      }),
    );
    scene.add(stars);

    const globe = new THREE.Group();
    scene.add(globe);
    const core = new THREE.Mesh(
      new THREE.SphereGeometry(2.23, 48, 32),
      new THREE.MeshBasicMaterial({
        color: 0x08232d,
        transparent: true,
        opacity: 0.42,
      }),
    );
    globe.add(core);
    const wireframe = new THREE.Mesh(
      new THREE.SphereGeometry(2.24, 40, 28),
      new THREE.MeshBasicMaterial({
        color: 0x52cbbd,
        wireframe: true,
        transparent: true,
        opacity: 0.25,
      }),
    );
    globe.add(wireframe);
    const orbit = new THREE.Mesh(
      new THREE.TorusGeometry(2.75, 0.012, 8, 140),
      new THREE.MeshBasicMaterial({
        color: 0x6d94ff,
        transparent: true,
        opacity: 0.42,
      }),
    );
    orbit.rotation.set(1.12, 0.2, -0.35);
    globe.add(orbit);
    const skillPointsGeometry = new THREE.BufferGeometry();
    skillPointsGeometry.setAttribute(
      'position',
      new THREE.Float32BufferAttribute(
        globeSkills.flatMap((_, index) => spherePosition(index, globeSkills.length)),
        3,
      ),
    );
    const skillPoints = new THREE.Points(
      skillPointsGeometry,
      new THREE.PointsMaterial({
        color: 0x8af3d5,
        size: 0.075,
        transparent: true,
        opacity: 0.9,
      }),
    );
    globe.add(skillPoints);
    const sprites = globeSkills.map((name, index) => {
      const sprite = labelSprite(name);
      sprite.position.set(...spherePosition(index, globeSkills.length));
      globe.add(sprite);
      return sprite;
    });
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    let dragging = false;
    let moved = false;
    let lastX = 0;
    let lastY = 0;
    let frame = 0;
    const world = new THREE.Vector3();
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const resize = () => {
      renderer.setSize(mount.clientWidth, mount.clientHeight);
      camera.aspect = mount.clientWidth / mount.clientHeight;
      camera.position.z = mount.clientWidth < 480 ? 9.5 : 8.2;
      camera.updateProjectionMatrix();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(mount);
    resize();
    const canvas = renderer.domElement;
    canvas.style.touchAction = 'none';
    const down = (event: PointerEvent) => {
      dragging = true;
      moved = false;
      lastX = event.clientX;
      lastY = event.clientY;
      canvas.setPointerCapture(event.pointerId);
    };
    const move = (event: PointerEvent) => {
      if (!dragging) return;
      const dx = event.clientX - lastX;
      const dy = event.clientY - lastY;
      if (Math.abs(dx) + Math.abs(dy) > 2) moved = true;
      globe.rotation.y += dx * 0.007;
      globe.rotation.x += dy * 0.007;
      lastX = event.clientX;
      lastY = event.clientY;
    };
    const up = (event: PointerEvent) => {
      dragging = false;
      if (moved) return;
      const bounds = canvas.getBoundingClientRect();
      pointer.set(
        ((event.clientX - bounds.left) / bounds.width) * 2 - 1,
        -((event.clientY - bounds.top) / bounds.height) * 2 + 1,
      );
      raycaster.setFromCamera(pointer, camera);
      const hit = raycaster.intersectObjects(sprites)[0];
      if (hit?.object.userData.skill) setSelected(hit.object.userData.skill as string);
    };
    const wheel = (event: WheelEvent) => {
      event.preventDefault();
      camera.position.z = THREE.MathUtils.clamp(
        camera.position.z + Math.sign(event.deltaY) * 0.5,
        6,
        14,
      );
    };
    canvas.addEventListener('pointerdown', down);
    canvas.addEventListener('pointermove', move);
    canvas.addEventListener('pointerup', up);
    canvas.addEventListener('wheel', wheel, { passive: false });
    const render = () => {
      if (!reduced && !dragging) globe.rotation.y += 0.002;
      globe.updateMatrixWorld();
      for (const sprite of sprites) sprite.visible = sprite.getWorldPosition(world).z > 0;
      renderer.render(scene, camera);
      frame = requestAnimationFrame(render);
    };
    render();
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      canvas.removeEventListener('pointerdown', down);
      canvas.removeEventListener('pointermove', move);
      canvas.removeEventListener('pointerup', up);
      canvas.removeEventListener('wheel', wheel);
      sprites.forEach((sprite) => {
        sprite.material.map?.dispose();
        sprite.material.dispose();
      });
      wireframe.geometry.dispose();
      (wireframe.material as THREE.Material).dispose();
      core.geometry.dispose();
      (core.material as THREE.Material).dispose();
      orbit.geometry.dispose();
      (orbit.material as THREE.Material).dispose();
      skillPoints.geometry.dispose();
      (skillPoints.material as THREE.Material).dispose();
      stars.geometry.dispose();
      (stars.material as THREE.Material).dispose();
      renderer.dispose();
      mount.removeChild(canvas);
    };
  }, []);

  const matching = selected
    ? allProjects.filter((project) => project.tech.includes(selected))
    : [];
  return (
    <section className="grid gap-5 lg:grid-cols-[minmax(0,1.55fr)_minmax(280px,0.75fr)]">
      <div
        className="relative isolate overflow-hidden rounded-3xl border border-border-subtle shadow-[0_24px_80px_-35px_rgba(45,212,191,0.25)]"
        style={{
          background:
            'radial-gradient(ellipse at 50% 48%, rgba(45,212,191,0.12), transparent 52%), radial-gradient(ellipse at 82% 18%, rgba(109,148,255,0.12), transparent 38%), var(--surface)',
        }}
      >
        <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(135deg,rgba(255,255,255,0.04),transparent_34%,transparent_70%,rgba(45,212,191,0.04))]" />
        <div className="relative z-10 flex items-center justify-between gap-3 px-4 pt-4 sm:px-6 sm:pt-5">
          <span className="rounded-full border border-teal-300/20 bg-teal-300/10 px-3 py-1 text-[10px] font-semibold tracking-[0.18em] text-teal-200">
            {language === 'fa' ? 'نقشه فناوری' : 'TECH MAP'}
          </span>
          <span className="flex items-center gap-2 text-xs text-fg-subtle">
            <span className="size-1.5 rounded-full bg-teal-300 shadow-[0_0_12px_rgba(94,234,212,0.9)]" />
            {language === 'fa'
              ? `${globeSkills.length} مهارت روی کره`
              : `${globeSkills.length} skills on globe`}
          </span>
        </div>
        <div
          ref={mountRef}
          role="img"
          aria-label={language === 'fa' ? 'کره سه‌بعدی مهارت‌ها' : '3D skills globe'}
          className="relative z-0 h-[min(105vw,560px)] min-h-[340px] w-full sm:h-[min(70vw,600px)] sm:min-h-[440px]"
        />
        <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 flex justify-center bg-gradient-to-t from-surface/90 via-surface/50 to-transparent px-4 pb-4 pt-12">
          <span className="rounded-full border border-border-subtle bg-bg/70 px-3 py-1.5 text-[11px] text-fg-muted backdrop-blur">
            {language === 'fa'
              ? 'بکشید تا بچرخد  ·  اسکرول کنید تا بزرگ‌نمایی شود  ·  یک برچسب را انتخاب کنید'
              : 'Drag to rotate  ·  Scroll to zoom  ·  Select a label'}
          </span>
        </div>
      </div>

      <aside className="flex min-h-[400px] flex-col overflow-hidden rounded-3xl border border-border-subtle bg-surface shadow-[var(--shadow)]">
        <div className="border-b border-border-subtle p-5">
          <p className="text-[10px] font-semibold tracking-[0.18em] text-accent">
            {language === 'fa' ? 'کاوش' : 'EXPLORE'}
          </p>
          <div className="mt-1 flex items-end justify-between gap-3">
            <h2 className="text-lg font-semibold">
              {language === 'fa' ? 'مهارت‌ها' : 'Skills'}
            </h2>
            <span className="text-xs text-fg-subtle">{uniqueSkillNames.length}</span>
          </div>
          <p className="mt-1 text-xs text-fg-muted">
            {language === 'fa'
              ? 'برای دیدن پروژه‌های مرتبط، یک مهارت را انتخاب کنید.'
              : 'Choose a skill to see the projects connected to it.'}
          </p>
        </div>

        <div
          className="flex max-h-[min(34vh,300px)] flex-wrap content-start gap-2 overflow-y-auto p-4 sm:max-h-[min(42vh,360px)]"
          aria-label={
            language === 'fa'
              ? 'انتخاب مهارت با صفحه‌کلید'
              : 'Select a skill with keyboard'
          }
        >
          {uniqueSkillNames.map((skill) => (
            <button
              key={skill}
              type="button"
              onClick={() => setSelected(skill)}
              aria-pressed={selected === skill}
              className={`rounded-full border px-3 py-1.5 text-xs transition-colors ${selected === skill ? 'border-accent bg-accent-soft text-accent' : 'border-border-subtle bg-bg/40 text-fg-muted hover:border-accent/60 hover:text-fg'}`}
            >
              {skill}
            </button>
          ))}
        </div>

        <div
          className="mt-auto border-t border-border-subtle bg-bg/35 p-5"
          aria-live="polite"
        >
          {selected ? (
            <>
              <p className="text-[10px] font-semibold tracking-[0.16em] text-fg-subtle">
                {language === 'fa' ? 'مهارت انتخاب‌شده' : 'SELECTED SKILL'}
              </p>
              <h3 className="mt-1 text-base font-semibold text-accent">{selected}</h3>
              {matching.length ? (
                <ul className="mt-3 space-y-2">
                  {matching.map((project) => (
                    <li
                      key={project.slug}
                      className="rounded-xl border border-border-subtle bg-surface px-3 py-2 text-sm text-fg"
                    >
                      {t(project.name)}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-xs text-fg-muted">
                  {language === 'fa'
                    ? 'هنوز پروژه‌ای ثبت نشده است.'
                    : 'No listed projects yet.'}
                </p>
              )}
            </>
          ) : (
            <div className="flex items-center gap-3 text-fg-muted">
              <span className="grid size-10 shrink-0 place-items-center rounded-2xl border border-accent/20 bg-accent-soft text-lg text-accent">
                ↗
              </span>
              <p className="text-xs leading-relaxed">
                {language === 'fa'
                  ? 'یک برچسب روی کره یا مهارت‌های این فهرست را انتخاب کنید.'
                  : 'Select a globe label or a skill from this list.'}
              </p>
            </div>
          )}
        </div>
      </aside>
    </section>
  );
}
