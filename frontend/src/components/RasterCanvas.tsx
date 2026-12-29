import React, { useEffect, useRef } from 'react';

interface RasterCanvasProps {
  grid: number[][];
  mode: 'index' | 'mask' | 'change';
  label: string;
  size?: number;
}

export function RasterCanvas({ grid, mode, label, size = 216 }: RasterCanvasProps) {
  const ref = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !grid.length) return;
    const rows = grid.length;
    const cols = grid[0].length;
    canvas.width = cols;
    canvas.height = rows;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const img = ctx.createImageData(cols, rows);

    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const val = grid[r][c];
        const idx = (r * cols + c) * 4;
        let R = 20, G = 24, B = 22;

        if (mode === 'index') {
          // -1 (land/dry) = dark charcoal/brown, 0 = slate, +1 (water) = emerald/cyan
          if (val > 0) {
            const t = Math.min(1, val / 0.7);
            R = Math.round(14 + (1 - t) * 20);
            G = Math.round(110 + t * 120);
            B = Math.round(105 + t * 125);
          } else {
            const t = Math.min(1, Math.abs(val) / 0.7);
            R = Math.round(35 + t * 38);
            G = Math.round(32 + t * 24);
            B = Math.round(28 + t * 14);
          }
        } else if (mode === 'mask') {
          if (val > 0.5) {
            R = 16; G = 185; B = 129; // water emerald
          } else {
            R = 20; G = 26; B = 23; // land charcoal
          }
        } else if (mode === 'change') {
          if (val === 1) {
            R = 20; G = 120; B = 145; // persistent water
          } else if (val === 2) {
            R = 132; G = 204; B = 22; // water gain (lime)
          } else if (val === -1) {
            R = 244; G = 63; B = 94; // water loss (rose)
          } else {
            R = 17; G = 22; B = 20; // land
          }
        }

        img.data[idx] = R;
        img.data[idx + 1] = G;
        img.data[idx + 2] = B;
        img.data[idx + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }, [grid, mode]);

  return (
    <div className="flex flex-col items-center gap-2">
      <div className="border border-border rounded-lg overflow-hidden bg-obsidian p-1">
        <canvas
          ref={ref}
          style={{ width: size, height: size, imageRendering: 'pixelated' }}
          className="rounded"
        />
      </div>
      <span className="text-[11px] text-slate-400 font-medium">{label}</span>
    </div>
  );
}
