"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import type { Group, Mesh, Points } from "three";

const PARTICLE_COUNT = 500;

const AGENTS = [
  { color: "#ff6b3e", speed: 0.5, radius: 1.95, phase: 0, size: 0.09 },
  { color: "#fb923c", speed: -0.38, radius: 2.2, phase: 1.6, size: 0.07 },
  { color: "#2a9d9f", speed: 0.44, radius: 2.05, phase: 3.1, size: 0.08 },
  { color: "#2a9d9f", speed: -0.3, radius: 2.4, phase: 4.7, size: 0.06 },
];

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const onChange = () => setReduced(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);
  return reduced;
}

function useDocumentHidden(): boolean {
  const [hidden, setHidden] = useState(false);
  useEffect(() => {
    const onChange = () => setHidden(document.hidden);
    document.addEventListener("visibilitychange", onChange);
    return () => document.removeEventListener("visibilitychange", onChange);
  }, []);
  return hidden;
}

function Core({ animate }: { animate: boolean }) {
  const ref = useRef<Group>(null);
  useFrame((_, dt) => {
    if (!animate || !ref.current) return;
    ref.current.rotation.y += dt * 0.25;
    ref.current.rotation.x += dt * 0.08;
  });
  return (
    <group ref={ref}>
      <mesh>
        <icosahedronGeometry args={[1.15, 1]} />
        <meshBasicMaterial
          wireframe
          color="#ff6b3e"
          transparent
          opacity={0.5}
        />
      </mesh>
      <mesh>
        <sphereGeometry args={[0.5, 32, 32]} />
        <meshBasicMaterial color="#ff6b3e" transparent opacity={0.15} />
      </mesh>
    </group>
  );
}

function AgentOrbit({
  color,
  speed,
  radius,
  phase,
  size,
  animate,
}: {
  color: string;
  speed: number;
  radius: number;
  phase: number;
  size: number;
  animate: boolean;
}) {
  const ref = useRef<Mesh>(null);
  useFrame((state) => {
    if (!animate || !ref.current) return;
    const t = state.clock.elapsedTime * speed + phase;
    ref.current.position.set(
      Math.cos(t) * radius,
      Math.sin(t * 2) * 0.35,
      Math.sin(t) * radius
    );
  });
  return (
    <mesh ref={ref}>
      <sphereGeometry args={[size, 24, 24]} />
      <meshBasicMaterial color={color} transparent opacity={0.9} />
    </mesh>
  );
}

function Particles({ animate }: { animate: boolean }) {
  const ref = useRef<Points>(null);
  const positions = useMemo(() => {
    const arr = new Float32Array(PARTICLE_COUNT * 3);
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const r = 4 + Math.random() * 6;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      arr[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      arr[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta) * 0.6;
      arr[i * 3 + 2] = r * Math.cos(phi);
    }
    return arr;
  }, []);

  useFrame((_, dt) => {
    if (!animate || !ref.current) return;
    ref.current.rotation.y += dt * 0.012;
  });

  return (
    <points ref={ref}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial
        size={0.035}
        color="#ffffff"
        transparent
        opacity={0.35}
        sizeAttenuation
        depthWrite={false}
      />
    </points>
  );
}

function CameraRig({ animate }: { animate: boolean }) {
  useFrame((state) => {
    if (!animate) return;
    state.camera.position.x +=
      (state.pointer.x * 0.6 - state.camera.position.x) * 0.05;
    state.camera.position.y +=
      (1 + state.pointer.y * 0.4 - state.camera.position.y) * 0.05;
    state.camera.lookAt(0, 0, 0);
  });
  return null;
}

export default function ChatScene({ className = "" }: { className?: string }) {
  const reduced = usePrefersReducedMotion();
  const hidden = useDocumentHidden();
  const animate = !reduced && !hidden;

  return (
    <div className={className} aria-hidden="true">
      <Canvas
        dpr={[1, 1.75]}
        camera={{ position: [0, 1, 5.5], fov: 45 }}
        frameloop={reduced ? "demand" : hidden ? "never" : "always"}
        gl={{ antialias: true, alpha: true }}
      >
        <CameraRig animate={animate} />
        <Core animate={animate} />
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[2.1, 0.004, 6, 160]} />
          <meshBasicMaterial color="#ffffff" transparent opacity={0.18} />
        </mesh>
        <mesh rotation={[Math.PI / 2, 0.4, 0.3]}>
          <torusGeometry args={[2.4, 0.003, 6, 160]} />
          <meshBasicMaterial color="#2a9d9f" transparent opacity={0.15} />
        </mesh>
        {AGENTS.map((a) => (
          <AgentOrbit key={a.phase} {...a} animate={animate} />
        ))}
        <Particles animate={animate} />
      </Canvas>
    </div>
  );
}
