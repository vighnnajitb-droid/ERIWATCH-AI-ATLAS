import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';

export interface HydroLayerFlags {
  watersheds: boolean;
  catchments: boolean;
  lakes: boolean;
  rivers: boolean;
  stations: boolean;
  community: boolean;
  alerts: boolean;
}

interface HydrologicalMapProps {
  watersheds: any[];
  rivers: any[];
  stations: any[];
  communityLocations: any[];
  alertLocations: any[];
  layers: HydroLayerFlags;
  selectedLakeId?: string | null;
  selectedRiverId?: string | null;
  highlightLakeIds?: string[];
  highlightRiverIds?: string[];
  activeBasin?: string;
  onSelectLake: (lake: any) => void;
  onSelectRiver: (river: any) => void;
  height?: string;
}

export function HydrologicalMap({
  watersheds,
  rivers,
  stations,
  communityLocations,
  alertLocations,
  layers,
  selectedLakeId,
  selectedRiverId,
  highlightLakeIds = [],
  highlightRiverIds = [],
  activeBasin = 'all',
  onSelectLake,
  onSelectRiver,
  height = '470px',
}: HydrologicalMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const groupRef = useRef<L.LayerGroup | null>(null);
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
    tileLayer.on('tileerror', () => setTileError(true));
    tileLayer.on('tileload', () => setTileError(false));
    tileLayer.addTo(map);
    groupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = groupRef.current;
    const map = mapRef.current;
    if (!group || !map) return;
    group.clearLayers();

    const fitPts: L.LatLngExpression[] = [];
    const scopedWs =
      activeBasin === 'all'
        ? watersheds
        : watersheds.filter((w) => w.name === activeBasin);

    // 1. Watershed boundary hulls
    if (layers.watersheds) {
      scopedWs.forEach((ws) => {
        if (!ws.watershed_boundary_geojson) return;
        const poly = L.geoJSON(ws.watershed_boundary_geojson, {
          style: {
            color: 'rgb(var(--info))',
            weight: 2,
            dashArray: '8 5',
            fillColor: 'rgb(var(--info))',
            fillOpacity: 0.05,
          },
        });
        poly.bindTooltip(`${ws.name} (${ws.watershed_id})`, { sticky: true });
        poly.addTo(group);
      });
    }

    // 2. Catchment polygons
    if (layers.catchments) {
      scopedWs.forEach((ws) => {
        (ws.water_bodies || []).forEach((wb: any) => {
          if (!wb.catchment_geojson) return;
          L.geoJSON(wb.catchment_geojson, {
            style: {
              color: 'rgb(var(--info))',
              weight: 1.2,
              dashArray: '4 4',
              fillColor: 'rgb(var(--acc))',
              fillOpacity: 0.06,
            },
          }).addTo(group);
        });
      });
    }

    // 3. Rivers, tributaries & channels
    const hasHighlight = highlightRiverIds.length > 0 || highlightLakeIds.length > 0;
    if (layers.rivers) {
      const scopedRivers =
        activeBasin === 'all' ? rivers : rivers.filter((r) => r.basin === activeBasin);
      scopedRivers.forEach((riv) => {
        const isSelected = riv.id === selectedRiverId;
        const isConnected = highlightRiverIds.includes(riv.id);
        const styleColor =
          riv.segment_type === 'river_mainstem'
            ? 'rgb(var(--info))'
            : riv.segment_type === 'tributary'
            ? 'rgb(var(--info))'
            : riv.segment_type === 'urban_drainage'
            ? 'rgb(var(--warn))'
            : 'rgb(var(--info))';

        const line = L.polyline(riv.coordinates, {
          color: isSelected || isConnected ? 'rgb(var(--acc2))' : styleColor,
          weight: isSelected || isConnected ? 5 : riv.segment_type === 'river_mainstem' ? 4 : 2.8,
          dashArray: riv.segment_type === 'transfer_canal' ? '7 4' : undefined,
          opacity: hasHighlight && !isConnected && !isSelected ? 0.25 : 0.94,
        });
        line.bindTooltip(
          `<div style="font-size:11px;"><strong>${riv.name}</strong><br/>${riv.id} · ${riv.segment_type.replace('_', ' ')}<br/>Flow: Data unavailable</div>`,
          { sticky: true }
        );
        line.on('click', () => onSelectRiver(riv));
        line.addTo(group);
        riv.coordinates.forEach((pt: [number, number]) => fitPts.push(pt));
      });
    }

    // 4. Lakes & reservoirs
    if (layers.lakes) {
      scopedWs.forEach((ws) => {
        (ws.water_bodies || []).forEach((wb: any) => {
          const isSelected = wb.id === selectedLakeId;
          const isConnected = highlightLakeIds.includes(wb.id);
          const isHigh = wb.anomaly_severity === 'high' || (wb.health_score ?? 100) < 48;
          const isMed = wb.is_anomalous || (wb.health_score ?? 100) < 68;
          const color = isHigh ? 'rgb(var(--crit))' : isMed ? 'rgb(var(--warn))' : 'rgb(var(--acc))';
          const dimmed = hasHighlight && !isSelected && !isConnected;

          if (wb.boundary_geojson) {
            const poly = L.geoJSON(wb.boundary_geojson, {
              style: {
                color: isSelected ? 'rgb(var(--acc2))' : isConnected ? 'rgb(var(--info))' : color,
                weight: isSelected ? 3 : isConnected ? 2.6 : 1.8,
                fillColor: color,
                fillOpacity: dimmed ? 0.08 : isSelected ? 0.45 : isConnected ? 0.35 : 0.28,
                opacity: dimmed ? 0.35 : 1,
              },
            });
            poly.bindTooltip(
              `<div style="font-size:11px;"><strong>${wb.name}</strong><br/>${wb.latest_area_km2 ?? 'n/a'} km² (${wb.latest_fill_pct ?? 'n/a'}%)</div>`,
              { sticky: true }
            );
            poly.on('click', () => onSelectLake(wb));
            poly.addTo(group);
          }

          const marker = L.circleMarker([wb.latitude, wb.longitude], {
            radius: isSelected ? 8.5 : isConnected ? 7.5 : 6,
            color: isSelected ? 'rgb(var(--acc2))' : isConnected ? 'rgb(var(--info))' : 'rgb(var(--bg))',
            weight: 2,
            fillColor: color,
            fillOpacity: dimmed ? 0.3 : 0.96,
          });
          marker.on('click', () => onSelectLake(wb));
          marker.addTo(group);
          fitPts.push([wb.latitude, wb.longitude]);
        });
      });
    }

    // 5. Monitoring stations (violet diamond markers)
    if (layers.stations) {
      const scopedStns =
        activeBasin === 'all' ? stations : stations.filter((s) => s.basin === activeBasin);
      scopedStns.forEach((st) => {
        const icon = L.divIcon({
          className: '',
          html: `<div style="width:11px;height:11px;background:rgb(var(--acc2));border:1.5px solid rgb(var(--bg));transform:rotate(45deg);box-shadow:0 0 4px rgba(0,0,0,0.6);"></div>`,
          iconSize: [11, 11],
          iconAnchor: [5.5, 5.5],
        });
        L.marker([st.latitude, st.longitude], { icon })
          .bindTooltip(
            `<div style="font-size:11px;"><strong>${st.name}</strong><br/>${st.id}<br/>Live gauge: Data unavailable</div>`
          )
          .addTo(group);
      });
    }

    // 6. Community observation locations (amber squares/dots)
    if (layers.community) {
      const scopedComm =
        activeBasin === 'all'
          ? communityLocations
          : communityLocations.filter((c) => c.basin === activeBasin);
      scopedComm.forEach((c) => {
        L.circleMarker([c.latitude, c.longitude], {
          radius: 4.5,
          color: 'rgb(var(--bg))',
          weight: 1.5,
          fillColor: 'rgb(var(--warnt))',
          fillOpacity: 0.95,
        })
          .bindTooltip(
            `<div style="font-size:11px;"><strong>Citizen Report (${c.status})</strong><br/>${c.title}</div>`
          )
          .addTo(group);
      });
    }

    // 7. Active alert markers (rose ringed markers)
    if (layers.alerts) {
      const scopedAlerts =
        activeBasin === 'all'
          ? alertLocations
          : alertLocations.filter((a) => a.basin === activeBasin);
      scopedAlerts.forEach((a) => {
        L.circleMarker([a.latitude, a.longitude], {
          radius: 10,
          color: 'rgb(var(--crit))',
          weight: 2.2,
          fillColor: 'rgb(var(--crit))',
          fillOpacity: 0.18,
        })
          .bindTooltip(
            `<div style="font-size:11px;"><strong>Alert (${a.priority.toUpperCase()})</strong><br/>${a.water_body_name}<br/>${a.reason}</div>`
          )
          .addTo(group);
      });
    }

    if (fitPts.length > 0 && !selectedLakeId && !selectedRiverId) {
      map.fitBounds(L.latLngBounds(fitPts), { padding: [32, 32], maxZoom: 11 });
    }
  }, [
    watersheds,
    rivers,
    stations,
    communityLocations,
    alertLocations,
    layers,
    selectedLakeId,
    selectedRiverId,
    highlightLakeIds,
    highlightRiverIds,
    activeBasin,
    onSelectLake,
    onSelectRiver,
  ]);

  return (
    <div className="relative w-full" style={{ height }}>
      <div
        ref={containerRef}
        style={{ height }}
        className="w-full rounded-xl overflow-hidden border border-border z-0"
      />
      {tileError && (
        <div className="pointer-events-none absolute top-3 right-3 z-[400] px-2.5 py-1 rounded-md bg-charcoal/90 border border-amber-500/40 text-[11px] text-amber-200">
          Basemap tiles unavailable — displaying hydrological layers only
        </div>
      )}
    </div>
  );
}
