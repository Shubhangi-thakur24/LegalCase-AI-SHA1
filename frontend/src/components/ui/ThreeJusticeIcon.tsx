import { useEffect, useRef, useState } from "react";
import type { BufferGeometry, Group, MeshStandardMaterial, WebGLRenderer } from "three";
import { Scale } from "lucide-react";
import { cn } from "@/utils/cn";

export function ThreeJusticeIcon({ className, size = 64 }: { className?: string; size?: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [ready, setReady] = useState(false);
  const [webglUnavailable, setWebglUnavailable] = useState(false);

  useEffect(() => {
    const element = canvas.current;
    if (!element) return;

    let renderer: WebGLRenderer | undefined;
    let brass: MeshStandardMaterial | undefined;
    let frame = 0;
    let cancelled = false;
    const geometries: BufferGeometry[] = [];
    setReady(false);
    setWebglUnavailable(false);

    const timer = window.setTimeout(() => {
      void import("three").then((THREE) => {
        if (cancelled || !canvas.current) return;
        const scene = new THREE.Scene();
        renderer = new THREE.WebGLRenderer({ canvas: element, alpha: true, antialias: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
        renderer.setSize(size, size, false);
        renderer.setClearColor(0x000000, 0);

        const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 10);
        camera.position.set(0, 0, 3.3);
        scene.add(new THREE.AmbientLight(0xffffff, 2.1));
        const keyLight = new THREE.DirectionalLight(0xffe2ae, 3.2);
        keyLight.position.set(-2, 3, 4);
        scene.add(keyLight);

        const material = brass = new THREE.MeshStandardMaterial({ color: 0xa77736, metalness: 0.72, roughness: 0.28 });
        const model = new THREE.Group();
        scene.add(model);
        const add = (target: Group, geometry: BufferGeometry, x: number, y: number) => {
          geometries.push(geometry);
          const mesh = new THREE.Mesh(geometry, material);
          mesh.position.set(x, y, 0);
          target.add(mesh);
        };

        add(model, new THREE.CylinderGeometry(0.035, 0.045, 0.95, 16), 0, -0.02);
        add(model, new THREE.CylinderGeometry(0.3, 0.3, 0.07, 24), 0, -0.56);
        add(model, new THREE.CylinderGeometry(0.22, 0.28, 0.07, 24), 0, -0.49);
        add(model, new THREE.SphereGeometry(0.075, 16, 12), 0, 0.52);

        const beam = new THREE.Group();
        beam.position.y = 0.34;
        model.add(beam);
        add(beam, new THREE.BoxGeometry(1.28, 0.045, 0.08), 0, 0);
        for (const x of [-0.52, 0.52]) {
          add(beam, new THREE.CylinderGeometry(0.008, 0.008, 0.42, 8), x, -0.22);
          add(beam, new THREE.CylinderGeometry(0.19, 0.14, 0.08, 24), x, -0.46);
        }

        const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        const render = (time: number) => {
          beam.rotation.z = reducedMotion ? 0 : Math.sin(time * 0.0008) * 0.055;
          renderer?.render(scene, camera);
          if (!reducedMotion) frame = window.requestAnimationFrame(render);
        };
        setReady(true);
        render(0);
      }).catch(() => {
        geometries.forEach((geometry) => geometry.dispose());
        brass?.dispose();
        renderer?.dispose();
        if (!cancelled) setWebglUnavailable(true);
      });
    }, 180);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      window.cancelAnimationFrame(frame);
      geometries.forEach((geometry) => geometry.dispose());
      brass?.dispose();
      renderer?.dispose();
    };
  }, [size]);

  return (
    <span role="img" aria-label="Animated Scales of Justice" className={cn("relative inline-grid shrink-0 place-items-center", className)}>
      <canvas ref={canvas} aria-hidden="true" className={cn("h-full w-full", (!ready || webglUnavailable) && "hidden")} />
      {(!ready || webglUnavailable) && <Scale aria-hidden="true" className="h-7 w-7 text-brass" />}
    </span>
  );
}
