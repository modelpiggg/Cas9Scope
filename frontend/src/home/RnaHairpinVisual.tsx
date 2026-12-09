import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react';

type Point3 = { x: number; y: number; z: number };
const sequence = 'GGCCCUUUUCAGGGCC';
const stemPairs = [[0, 15], [1, 14], [2, 13], [3, 12], [4, 11], [5, 10]] as const;

// This is a designed SVG schematic inspired by the observed 1JWC hairpin core and
// hairpin topology. It is deliberately not presented as an atom-coordinate view.
function modelPoints(): Point3[] {
  return [
    { x: -70, y: -110, z: -8 }, { x: -72, y: -68, z: 12 },
    { x: -68, y: -26, z: -10 }, { x: -65, y: 16, z: 9 },
    { x: -62, y: 58, z: 5 }, { x: -59, y: 100, z: 16 },
    { x: -48, y: 124, z: 12 }, { x: -24, y: 140, z: 24 },
    { x: 21, y: 140, z: -13 }, { x: 48, y: 124, z: 2 },
    { x: 61, y: 100, z: -8 }, { x: 64, y: 58, z: 12 },
    { x: 67, y: 16, z: -11 }, { x: 70, y: -26, z: 8 },
    { x: 72, y: -68, z: -6 }, { x: 70, y: -110, z: 9 },
  ];
}

function project(point: Point3, angleX: number, angleY: number) {
  const cosY = Math.cos(angleY), sinY = Math.sin(angleY);
  const x = point.x * cosY + point.z * sinY;
  const z1 = -point.x * sinY + point.z * cosY;
  const cosX = Math.cos(angleX), sinX = Math.sin(angleX);
  const y = point.y * cosX - z1 * sinX;
  const z = point.y * sinX + z1 * cosX;
  const perspective = 660 / (660 + z);
  return { x: 340 + x * perspective * 1.25, y: 270 - y * perspective * 1.25, depth: z };
}

function smoothPath(points: { x: number; y: number }[]) {
  if (points.length < 2) return '';
  let path = `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;
  for (let i = 1; i < points.length; i += 1) {
    const previous = points[i - 1], current = points[i];
    const midX = (previous.x + current.x) / 2, midY = (previous.y + current.y) / 2;
    path += ` Q ${previous.x.toFixed(1)} ${previous.y.toFixed(1)} ${midX.toFixed(1)} ${midY.toFixed(1)}`;
    if (i === points.length - 1) path += ` T ${current.x.toFixed(1)} ${current.y.toFixed(1)}`;
  }
  return path;
}

function basePlate(point: { x: number; y: number }, toward: { x: number; y: number }, side: number) {
  const dx = toward.x - point.x, dy = toward.y - point.y;
  const length = Math.max(1, Math.hypot(dx, dy));
  const ux = dx / length, uy = dy / length, px = -uy, py = ux;
  const centerX = point.x + ux * 12, centerY = point.y + uy * 12;
  const nearX = centerX - ux * 10, nearY = centerY - uy * 10;
  const farX = centerX + ux * 12, farY = centerY + uy * 12;
  const width = 7.2 * side;
  return `${(nearX + px * width).toFixed(1)},${(nearY + py * width).toFixed(1)} ${(farX + px * width * .72).toFixed(1)},${(farY + py * width * .72).toFixed(1)} ${(farX - px * width * .72).toFixed(1)},${(farY - py * width * .72).toFixed(1)} ${(nearX - px * width).toFixed(1)},${(nearY - py * width).toFixed(1)}`;
}

export default function RnaHairpinVisual() {
  const [angles, setAngles] = useState({ x: -0.13, y: -0.34 });
  const [hovered, setHovered] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);
  const drag = useRef<{ x: number; y: number; angleX: number; angleY: number } | null>(null);
  const projected = useMemo(() => modelPoints().map(point => project(point, angles.x, angles.y)), [angles]);
  const backbone = smoothPath(projected);

  useEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setReducedMotion(media.matches);
    update(); media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    if (reducedMotion || hovered) return;
    let frame = 0, last = 0;
    const tick = (time: number) => {
      frame = requestAnimationFrame(tick);
      if (time - last < 64) return;
      last = time;
      setAngles(current => ({ ...current, y: current.y + 0.0012 }));
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [hovered, reducedMotion]);

  const onPointerDown = (event: PointerEvent<SVGSVGElement>) => {
    drag.current = { x: event.clientX, y: event.clientY, angleX: angles.x, angleY: angles.y };
    event.currentTarget.setPointerCapture(event.pointerId);
  };
  const onPointerMove = (event: PointerEvent<SVGSVGElement>) => {
    if (!drag.current) return;
    setAngles({
      x: Math.max(-0.74, Math.min(0.74, drag.current.angleX + (event.clientY - drag.current.y) * 0.005)),
      y: drag.current.angleY + (event.clientX - drag.current.x) * 0.005,
    });
  };

  return <div className="rna-visual" onPointerEnter={() => setHovered(true)} onPointerLeave={() => { setHovered(false); drag.current = null; }}>
    <div className="rna-visual-glow" aria-hidden="true" />
    <svg className="rna-hero-svg" data-testid="rna-hairpin-visual" data-angle={`${angles.x.toFixed(3)},${angles.y.toFixed(3)}`} viewBox="0 0 680 540" role="img" aria-label="可拖动观察的 RNA UUUC 发卡结构示意图" onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}>
      <defs>
        <linearGradient id="rnaBackbone" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#9A8CB8" /><stop offset=".46" stopColor="#7892A7" /><stop offset="1" stopColor="#A2B3C0" /></linearGradient>
        <linearGradient id="rnaBaseFront" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#E6DFEF" /><stop offset=".5" stopColor="#B9C8D7" /><stop offset="1" stopColor="#8199AC" /></linearGradient>
        <linearGradient id="rnaBaseBack" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#D9CFE5" /><stop offset="1" stopColor="#A18FAF" /></linearGradient>
        <filter id="rnaSoftShadow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9" /></filter>
        <filter id="rnaBaseShadow" x="-40%" y="-40%" width="180%" height="180%"><feDropShadow dx="0" dy="3" stdDeviation="2.5" floodColor="#526C7E" floodOpacity=".17" /></filter>
      </defs>
      <ellipse cx="340" cy="480" rx="155" ry="18" fill="#879BAA" opacity=".12" filter="url(#rnaSoftShadow)" />
      {stemPairs.map(([left, right], index) => {
        const a = projected[left], b = projected[right];
        const alpha = Math.max(.42, Math.min(.82, .62 + (a.depth + b.depth) / 900));
        return <g key={`pair-${index}`} opacity={alpha}>
          <path d={`M ${a.x} ${a.y} Q ${(a.x + b.x) / 2 + 8} ${(a.y + b.y) / 2} ${b.x} ${b.y}`} fill="none" stroke="#D09BA9" strokeOpacity=".3" strokeWidth="1.4" />
          <path d={`M ${a.x + (b.x-a.x)*.32} ${a.y + (b.y-a.y)*.32} Q ${(a.x+b.x)/2} ${(a.y+b.y)/2-5} ${a.x+(b.x-a.x)*.68} ${a.y+(b.y-a.y)*.68}`} fill="none" stroke="#C48E9D" strokeWidth="2.1" strokeLinecap="round" />
        </g>;
      })}
      <path d={backbone} fill="none" stroke="#435D70" strokeOpacity=".14" strokeWidth="22" strokeLinecap="round" strokeLinejoin="round" />
      <path d={backbone} fill="none" stroke="url(#rnaBackbone)" strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" />
      <path d={backbone} fill="none" stroke="#FFFFFF" strokeOpacity=".64" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      {stemPairs.flatMap(([left, right], index) => {
        const a = projected[left], b = projected[right];
        return [
          <g key={`base-${left}`} filter="url(#rnaBaseShadow)" opacity={a.depth > 80 ? .82 : 1}>
            <polygon points={basePlate(a, b, 1)} fill="url(#rnaBaseBack)" stroke="#FFFFFF" strokeOpacity=".78" strokeWidth="1.2" />
            <text x={a.x} y={a.y + 4} className="rna-base-letter" textAnchor="middle">{sequence[left]}</text>
          </g>,
          <g key={`base-${right}`} filter="url(#rnaBaseShadow)" opacity={b.depth > 80 ? .82 : 1}>
            <polygon points={basePlate(b, a, -1)} fill="url(#rnaBaseFront)" stroke="#FFFFFF" strokeOpacity=".8" strokeWidth="1.2" />
            <text x={b.x} y={b.y + 4} className="rna-base-letter" textAnchor="middle">{sequence[right]}</text>
          </g>,
          <text key={`pair-index-${index}`} x={(a.x+b.x)/2} y={(a.y+b.y)/2+3} className="rna-pair-tick">·</text>,
        ];
      })}
      {[6, 7, 8, 9].map(index => {
        const point = projected[index];
        return <g key={`loop-${index}`} filter="url(#rnaBaseShadow)">
          <rect x={point.x - 10} y={point.y - 13} width="20" height="26" rx="8" fill={index % 2 ? '#B8A7C9' : '#D4C9DF'} stroke="#FFFFFF" strokeWidth="1.5" />
          <text x={point.x} y={point.y + 4} className="rna-base-letter" textAnchor="middle">{sequence[index]}</text>
        </g>;
      })}
      <text x={projected[0].x - 31} y={projected[0].y + 22} className="rna-end-label">5′</text>
      <text x={projected[15].x + 18} y={projected[15].y + 23} className="rna-end-label">3′</text>
    </svg>
    <div className="rna-float-tag tag-stem"><i />Stem · 6 bp</div>
    <div className="rna-float-tag tag-loop"><i />UUUC tetraloop</div>
    <div className="rna-structure-chip"><span>RNA</span><code>GGCCCUUUUCAGGGCC</code><small>((((((....))))))</small></div>
    <div className="rna-visual-caption"><span><b>1JWC 发卡核心启发</b> · 科学示意</span><span>非原子坐标复现 · 拖动观察</span></div>
  </div>;
}
