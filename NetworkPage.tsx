import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { MapContainer, TileLayer, Marker, Popup, Polygon, Circle } from 'react-leaflet';
import L from 'leaflet';
import { MapPin, Search, ShieldCheck, ArrowRight } from 'lucide-react';
import { apiFetch } from '../api';
import { StatusBadge } from '../components/Badges';
import { DonorMatch, MedicineCatalogItem, NetworkHospital } from '../types';

// Fix default Leaflet marker icons in Vite
const makePinIcon = (color: string) =>
  L.divIcon({
    className: 'custom-pin',
    html: `<div style="width:16px;height:16px;border-radius:9999px;background:${color};border:2.5px solid #ffffff;box-shadow:0 2px 6px rgba(0,0,0,0.4);"></div>`,
    iconSize: [16, 16],
    iconAnchor: [8, 8],
  });

const currentIcon = makePinIcon('#0f766e');
const donorIcon = makePinIcon('#10b981');
const memberIcon = makePinIcon('#3b82f6');

export const NetworkPage: React.FC = () => {
  const navigate = useNavigate();
  const [hospitals, setHospitals] = useState<NetworkHospital[]>([]);
  const [medicines, setMedicines] = useState<MedicineCatalogItem[]>([]);
  const [selectedMedId, setSelectedMedId] = useState<number>(1);
  const [requiredQty, setRequiredQty] = useState<string>('30');
  const [radiusKm, setRadiusKm] = useState<string>('20');
  const [searchResult, setSearchResult] = useState<any>(null);
  const [loadingMap, setLoadingMap] = useState(true);
  const [searching, setSearching] = useState(false);
  const [showH3Grid, setShowH3Grid] = useState(true);
  const [error, setError] = useState('');

  const loadHospitals = async (medId?: number) => {
    try {
      const qs = medId ? `?medicine_id=${medId}` : '';
      const res = await apiFetch<{ hospitals: NetworkHospital[] }>(`/api/network/hospitals${qs}`);
      setHospitals(res.hospitals);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoadingMap(false);
    }
  };

  useEffect(() => {
    apiFetch<{ medicines: MedicineCatalogItem[] }>('/api/inventory/medicines')
      .then((res) => {
        setMedicines(res.medicines);
        if (res.medicines.length > 0) {
          setSelectedMedId(res.medicines[0].id);
          loadHospitals(res.medicines[0].id);
        } else {
          loadHospitals();
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSearching(true);
    try {
      await loadHospitals(selectedMedId);
      const res = await apiFetch('/api/network/search', {
        method: 'POST',
        body: JSON.stringify({
          medicine_id: Number(selectedMedId),
          required_quantity: Number(requiredQty),
          radius_km: Number(radiusKm),
          min_shelf_life_days: 15,
        }),
      });
      setSearchResult(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSearching(false);
    }
  };

  const handleRequestWithDonor = async (donor: DonorMatch) => {
    try {
      // Create request & immediately create proposal
      const reqRes = await apiFetch<{ request: { id: number } }>('/api/redistribution/requests', {
        method: 'POST',
        body: JSON.stringify({
          medicine_id: Number(selectedMedId),
          requested_quantity: Number(requiredQty),
        }),
      });
      await apiFetch('/api/redistribution/proposals', {
        method: 'POST',
        body: JSON.stringify({
          request_id: reqRes.request.id,
          donor_hospital_id: donor.hospital_id,
          batch_id: donor.primary_batch.batch_id,
          proposed_quantity: donor.recommended_transfer_qty,
        }),
      });
      navigate('/redistribution');
    } catch (err: any) {
      setError(err.message);
    }
  };

  const currentHospital = hospitals.find((h) => h.is_current_hospital);
  const center: [number, number] = currentHospital ? [currentHospital.latitude, currentHospital.longitude] : [13.03, 80.23];
  const matchedIds = new Set((searchResult?.donors || []).map((d: DonorMatch) => d.hospital_id));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Hospital Network & Geospatial Matching</h2>
          <p className="text-xs text-slate-500">
            Uber H3 hexagonal indexing + GPS distance filtering across registered Chennai demo hospitals (DEMO DATA)
          </p>
        </div>
        <label className="flex items-center gap-2 text-xs font-medium text-slate-700 bg-white px-3 py-1.5 rounded-lg border border-slate-200 cursor-pointer">
          <input type="checkbox" checked={showH3Grid} onChange={(e) => setShowH3Grid(e.target.checked)} />
          Show H3 Hexagonal Cells
        </label>
      </div>

      {/* Search Panel: Medicine -> Quantity -> Radius -> Search */}
      <form
        onSubmit={handleSearch}
        className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm grid grid-cols-1 md:grid-cols-12 gap-3 items-end"
      >
        <div className="md:col-span-5">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Medicine Name</label>
          <select
            value={selectedMedId}
            onChange={(e) => setSelectedMedId(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            {medicines.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name} ({m.strength} • {m.unit})
              </option>
            ))}
          </select>
        </div>
        <div className="md:col-span-2">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Required Quantity</label>
          <input
            type="number"
            min="1"
            required
            value={requiredQty}
            onChange={(e) => setRequiredQty(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div className="md:col-span-2">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Search Radius (km)</label>
          <input
            type="number"
            min="1"
            max="100"
            required
            value={radiusKm}
            onChange={(e) => setRadiusKm(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div className="md:col-span-3">
          <button
            type="submit"
            disabled={searching}
            className="w-full py-2 px-4 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold flex items-center justify-center gap-2"
          >
            <Search className="w-4 h-4" />
            {searching ? 'Searching H3 Grid...' : 'Search Hospitals'}
          </button>
        </div>
      </form>

      {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}

      {searchResult?.requester_assessment && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs">
            <span className="font-bold text-slate-900">Your Hospital Assessment ({searchResult.requester_assessment.medicine_name}): </span>
            <span className="text-slate-600">
              Usable {searchResult.requester_assessment.usable_stock} (Physical {searchResult.requester_assessment.physical_stock}) vs Safety Stock{' '}
              {searchResult.requester_assessment.minimum_safety_stock}.{' '}
              {searchResult.requester_assessment.priority_reason}
            </span>
          </div>
          <StatusBadge status={searchResult.requester_assessment.request_priority} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Leaflet OpenStreetMap */}
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 overflow-hidden shadow-sm">
          <div className="px-4 py-2.5 border-b border-slate-200 flex items-center justify-between text-xs bg-slate-50">
            <span className="font-semibold text-slate-800 flex items-center gap-1.5">
              <MapPin className="w-4 h-4 text-teal-600" />
              Chennai Demo Hospital Map (OpenStreetMap + H3 Res-7)
            </span>
            <div className="flex items-center gap-3 text-[11px]">
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-teal-700 inline-block" /> Your Hospital</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block" /> Eligible Donor</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-blue-500 inline-block" /> Network Member</span>
            </div>
          </div>
          <div className="h-[460px]">
            {!loadingMap && (
              <MapContainer center={center} zoom={12} className="h-full w-full">
                <TileLayer
                  attribution="&copy; OpenStreetMap contributors"
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />

                {currentHospital && (
                  <Circle
                    center={[currentHospital.latitude, currentHospital.longitude]}
                    radius={Number(radiusKm) * 1000}
                    pathOptions={{ color: '#0d9488', weight: 1.5, dashArray: '4 4', fillOpacity: 0.04 }}
                  />
                )}

                {showH3Grid &&
                  (searchResult?.h3_polygons || []).map((poly: any) => (
                    <Polygon
                      key={poly.h3_index}
                      positions={poly.boundary}
                      pathOptions={{ color: '#0891b2', weight: 1, fillColor: '#06b6d4', fillOpacity: 0.05 }}
                    />
                  ))}

                {hospitals.map((h) => {
                  const icon = h.is_current_hospital
                    ? currentIcon
                    : matchedIds.has(h.id) || h.has_eligible_surplus
                    ? donorIcon
                    : memberIcon;
                  return (
                    <Marker key={h.id} position={[h.latitude, h.longitude]} icon={icon}>
                      <Popup>
                        <div className="text-xs space-y-1 min-w-[200px]">
                          <div className="font-bold text-slate-900">{h.name}</div>
                          <div className="text-slate-500">{h.address}</div>
                          <div>H3 Cell: <code className="text-teal-700">{h.h3_index}</code></div>
                          <div>Distance: <strong>{h.distance_from_current_km} km</strong></div>
                          <div>Status: <strong>{h.availability_status}</strong></div>
                        </div>
                      </Popup>
                    </Marker>
                  );
                })}
              </MapContainer>
            )}
          </div>
        </div>

        {/* Ranked Matching Hospitals */}
        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col">
          <h3 className="text-sm font-bold text-slate-900 mb-1">Ranked Eligible Donor Hospitals</h3>
          <p className="text-xs text-slate-500 mb-3">
            Ranked by availability, transferable surplus above donor safety stock, GPS distance & shelf life.
          </p>

          <div className="space-y-3 overflow-y-auto max-h-[420px] pr-1">
            {!searchResult ? (
              <div className="text-xs text-slate-500 p-4 bg-slate-50 rounded-lg border border-slate-200">
                Select a medicine, required quantity, and radius above, then click <strong>Search Hospitals</strong> to run the 8-step H3 + GPS donor eligibility check.
              </div>
            ) : searchResult.donors.length === 0 ? (
              <div className="space-y-2">
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800 font-medium">
                  No eligible donor hospital found within {searchResult.radius_km} km. Procurement is recommended for this medicine.
                </div>
                {searchResult.unsuitable_reasons?.map((u: any) => (
                  <div key={u.hospital_id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
                    <div className="font-semibold text-slate-800">{u.hospital_name} ({u.distance_km} km)</div>
                    <div className="text-slate-600 mt-0.5">{u.reason}</div>
                  </div>
                ))}
              </div>
            ) : (
              searchResult.donors.map((d: DonorMatch, idx: number) => (
                <div key={d.hospital_id} className="p-3.5 rounded-xl border border-emerald-200 bg-emerald-50/30 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-xs font-bold text-slate-900">
                        #{idx + 1} {d.hospital_name}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {d.distance_km} km • H3 ring {d.h3_ring_distance} • Score {d.rank_score}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 text-[11px] font-bold">
                      Surplus: {d.transferable_surplus}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-[11px] bg-white p-2 rounded border border-slate-200">
                    <div>
                      <div className="text-slate-400">Batch</div>
                      <div className="font-semibold text-slate-800">{d.primary_batch.batch_number}</div>
                    </div>
                    <div>
                      <div className="text-slate-400">Expiry</div>
                      <div className="font-semibold text-slate-800">{d.primary_batch.expiry_date}</div>
                    </div>
                    <div>
                      <div className="text-slate-400">Donor After</div>
                      <div className="font-semibold text-emerald-700">
                        {d.donor_stock_after_transfer} (≥{d.donor_safety_stock})
                      </div>
                    </div>
                  </div>

                  <p className="text-[11px] text-slate-600 leading-relaxed">{d.explanation}</p>

                  <button
                    type="button"
                    onClick={() => handleRequestWithDonor(d)}
                    className="w-full py-1.5 px-3 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold flex items-center justify-center gap-1.5"
                  >
                    <ShieldCheck className="w-3.5 h-3.5" />
                    Generate Transfer Proposal ({d.recommended_transfer_qty} units)
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
