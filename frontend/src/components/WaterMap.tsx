import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import { WaterBodySummary } from '../types';

interface WaterMapProps {
  waterBodies: WaterBodySummary[];
  selectedId?: string;
  showCatchments?: boolean;
  showBoundaries?: boolean;
  onSelectWaterBody?: (id: string) => void;
  height?: string;
}

export function WaterMap({
  waterBodies,
  selectedId,
  showCatchments = false,
  showBoundaries = true,
  onSelectWaterBody,
  height = '460px',
}: WaterMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const [tileError, setTileError] = useState(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [12.78, 80.02],
      zoom: 9,
      zoomControl: true,
    });
    const tileLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    });
    tileLayer.on('tileerror', () => {
      setTileError(true);
    });
    tileLayer.on('tileload', () => {
      setTileError(false);
    });
    tileLayer.addTo(map);
    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    const map = mapRef.current;
    if (!group || !map) return;
    group.clearLayers();

    const boundsPts: L.LatLngExpression[] = [];

    waterBodies.forEach((wb) => {
      const isSelected = wb.id === selectedId;
      const isHigh = wb.anomaly_severity === 'high' || (wb.health_score ?? 100) < 48;
      const isMed = wb.is_anomalous || (wb.health_score ?? 100) < 68;
      const color = isHigh ? 'rgb(var(--crit))' : isMed ? 'rgb(var(--warn))' : 'rgb(var(--acc))';

      if (showCatchments && wb.catchment_geojson) {
        L.geoJSON(wb.catchment_geojson, {
          style: {
            color: 'rgb(var(--sub))',
            weight: 1,
            dashArray: '4 4',
            fillColor: 'rgb(var(--acc))',
            fillOpacity: 0.04,
          },
        }).addTo(group);
      }

      if (showBoundaries && wb.boundary_geojson) {
        const poly = L.geoJSON(wb.boundary_geojson, {
          style: {
            color: isSelected ? 'rgb(var(--acc2))' : color,
            weight: isSelected ? 2.8 : 1.8,
            fillColor: color,
            fillOpacity: isSelected ? 0.36 : 0.22,
          },
        });
        poly.on('click', () => onSelectWaterBody?.(wb.id));
        poly.addTo(group);
      }

      const marker = L.circleMarker([wb.latitude, wb.longitude], {
        radius: isSelected ? 8 : 6,
        color: isSelected ? 'rgb(var(--acc2))' : 'rgb(var(--bg))',
        weight: 2,
        fillColor: color,
        fillOpacity: 0.95,
      });

      const fillPct = wb.latest_observation?.fill_ratio_pct ?? wb.fill_ratio_pct ?? 'n/a';
      const area = wb.latest_observation?.water_area_km2 ?? wb.latest_area_km2 ?? 'n/a';

      marker.bindPopup(`
        <div style="min-width:190px;font-size:12px;line-height:1.45;">
          <div style="font-weight:600;color:rgb(var(--ink));margin-bottom:2px;">${wb.name}</div>
          <div style="color:rgb(var(--sub));font-size:11px;margin-bottom:6px;">${wb.id} · ${wb.district} · ${wb.category}</div>
          <div style="display:flex;justify-content:space-between;"><span>Water Spread:</span><strong style="color:rgb(var(--acct));">${area} km² (${fillPct}%)</strong></div>
          <div style="display:flex;justify-content:space-between;"><span>Health Index:</span><strong>${wb.health_score ?? 'n/a'} / 100</strong></div>
          <div style="display:flex;justify-content:space-between;"><span>Source:</span><span style="color:rgb(var(--warnt));">Demo Dataset</span></div>
        </div>
      `);
      marker.on('click', () => onSelectWaterBody?.(wb.id));
      marker.addTo(group);
      boundsPts.push([wb.latitude, wb.longitude]);
    });

    if (boundsPts.length > 0 && !selectedId) {
      map.fitBounds(L.latLngBounds(boundsPts), { padding: [36, 36], maxZoom: 11 });
    }
  }, [waterBodies, selectedId, showCatchments, showBoundaries, onSelectWaterBody]);

  return (
    <div className="relative w-full" style={{ height }}>
      <div
        ref={containerRef}
        style={{ height }}
        className="w-full rounded-xl overflow-hidden border border-border z-0"
      />
      {tileError && (
        <div className="pointer-events-none absolute top-3 right-3 z-[400] px-2.5 py-1 rounded-md bg-charcoal/90 border border-amber-500/40 text-[11px] text-amber-200">
          Basemap tiles unavailable — displaying water-body layers only
        </div>
      )}
    </div>
  );
}
