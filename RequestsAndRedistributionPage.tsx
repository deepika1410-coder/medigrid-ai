import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ArrowLeftRight, CheckCircle2, ClipboardList, Send, XCircle, Truck } from 'lucide-react';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { StatusBadge } from '../components/Badges';
import { DonorMatch, MedicineCatalogItem, MedicineRequestItem, TransferProposalItem } from '../types';

export const RequestsAndRedistributionPage: React.FC<{ mode: 'requests' | 'redistribution' }> = ({ mode }) => {
  const { user, refreshUnreadCount } = useAuth();
  const [searchParams] = useSearchParams();
  const [medicines, setMedicines] = useState<MedicineCatalogItem[]>([]);
  const [requests, setRequests] = useState<MedicineRequestItem[]>([]);
  const [proposals, setProposals] = useState<{ incoming_to_approve: TransferProposalItem[]; outgoing_requests: TransferProposalItem[] }>({
    incoming_to_approve: [],
    outgoing_requests: [],
  });
  const [selectedRequest, setSelectedRequest] = useState<MedicineRequestItem | null>(null);
  const [matching, setMatching] = useState<{ donors: DonorMatch[]; unsuitable_reasons: any[] } | null>(null);
  const [medId, setMedId] = useState<string>(searchParams.get('medicineId') || '');
  const [reqQty, setReqQty] = useState('40');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadAll = async () => {
    setLoading(true);
    try {
      const [medRes, reqRes, propRes] = await Promise.all([
        apiFetch<{ medicines: MedicineCatalogItem[] }>('/api/inventory/medicines'),
        apiFetch<{ requests: MedicineRequestItem[] }>('/api/redistribution/requests'),
        apiFetch<{ incoming_to_approve: TransferProposalItem[]; outgoing_requests: TransferProposalItem[] }>('/api/redistribution/proposals'),
      ]);
      setMedicines(medRes.medicines);
      setRequests(reqRes.requests);
      setProposals(propRes);
      if (!medId && medRes.medicines.length > 0) {
        setMedId(String(medRes.medicines[0].id));
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleCreateRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await apiFetch<{ request: MedicineRequestItem; matching: any }>('/api/redistribution/requests', {
        method: 'POST',
        body: JSON.stringify({ medicine_id: Number(medId), requested_quantity: Number(reqQty) }),
      });
      setSelectedRequest(res.request);
      setMatching(res.matching);
      setSuccess(`Created ${res.request.priority} priority request #${res.request.id} for ${res.request.medicine_name}.`);
      await loadAll();
      await refreshUnreadCount();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleMatchDonors = async (req: MedicineRequestItem) => {
    setError('');
    try {
      const res = await apiFetch<{ request: MedicineRequestItem; matching: any }>(`/api/redistribution/match/${req.id}?radius_km=25`);
      setSelectedRequest(res.request);
      setMatching(res.matching);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleCreateProposal = async (donor: DonorMatch) => {
    if (!selectedRequest) return;
    setError('');
    setSuccess('');
    try {
      const p = await apiFetch<TransferProposalItem>('/api/redistribution/proposals', {
        method: 'POST',
        body: JSON.stringify({
          request_id: selectedRequest.id,
          donor_hospital_id: donor.hospital_id,
          batch_id: donor.primary_batch.batch_id,
          proposed_quantity: donor.recommended_transfer_qty,
        }),
      });
      setSuccess(`Generated Transfer Proposal #${p.id} to ${donor.hospital_name} for ${p.proposed_quantity} ${p.unit}.`);
      await loadAll();
      await refreshUnreadCount();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleProposalAction = async (proposalId: number, action: 'approve' | 'reject' | 'complete') => {
    setError('');
    setSuccess('');
    try {
      await apiFetch(`/api/redistribution/proposals/${proposalId}/${action}`, { method: 'POST' });
      setSuccess(
        action === 'approve'
          ? `Proposal #${proposalId} approved and donor stock reserved.`
          : action === 'reject'
          ? `Proposal #${proposalId} rejected.`
          : `Simulated transfer #${proposalId} completed! Both hospital inventories updated.`
      );
      await loadAll();
      await refreshUnreadCount();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">
          {mode === 'requests' ? 'Medicine Requests & Minimum-Stock Prioritization' : 'Redistribution Centre & Transfer Approvals'}
        </h2>
        <p className="text-xs text-slate-500">
          Automatic priority calculation from usable vs safety stock, H3+GPS donor matching, approval revalidation & simulated transfer completion
        </p>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
      {success && <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-700">{success}</div>}

      {/* Create Request Form */}
      <form onSubmit={handleCreateRequest} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
        <div className="md:col-span-6">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Medicine Name</label>
          <select value={medId} onChange={(e) => setMedId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white">
            {medicines.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name} ({m.strength} • {m.unit})
              </option>
            ))}
          </select>
        </div>
        <div className="md:col-span-3">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Required Quantity</label>
          <input
            type="number"
            min="1"
            required
            value={reqQty}
            onChange={(e) => setReqQty(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
          />
        </div>
        <div className="md:col-span-3">
          <button type="submit" className="w-full py-2 px-4 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold flex items-center justify-center gap-2">
            <ClipboardList className="w-4 h-4" /> Submit & Prioritize Request
          </button>
        </div>
      </form>

      {/* Requests + Donor Matching */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Hospital Medicine Requests ({requests.length})</h3>
          {loading ? (
            <div className="text-xs text-slate-500 py-4">Loading requests...</div>
          ) : requests.length === 0 ? (
            <div className="text-xs text-slate-500 py-4">No requests submitted yet.</div>
          ) : (
            <div className="space-y-3 max-h-[420px] overflow-y-auto pr-1">
              {requests.map((req) => (
                <div key={req.id} className="p-3 rounded-lg border border-slate-200 bg-slate-50/70 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-xs font-bold text-slate-900">
                        #{req.id} {req.medicine_name} — {req.requested_quantity} {req.unit}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Usable: {req.current_usable_stock} (Phys: {req.current_physical_stock}) • Safety: {req.minimum_safety_stock} • Deficit: {req.stock_deficit}
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge status={req.priority} />
                      <StatusBadge status={req.status} />
                    </div>
                  </div>
                  <p className="text-[11px] text-slate-600">{req.priority_reason}</p>
                  <button
                    type="button"
                    onClick={() => handleMatchDonors(req)}
                    className="px-3 py-1 rounded bg-navy-900 hover:bg-navy-800 text-white text-[11px] font-semibold"
                  >
                    Find Nearby Eligible Donors
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-6 bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-1">Donor Hospital Matching</h3>
          <p className="text-xs text-slate-500 mb-3">
            {selectedRequest
              ? `Matching donors for Request #${selectedRequest.id}: ${selectedRequest.medicine_name} (${selectedRequest.requested_quantity} ${selectedRequest.unit})`
              : 'Select a request on the left or submit a new request to view ranked donor matches.'}
          </p>
          {matching && (
            <div className="space-y-3 max-h-[400px] overflow-y-auto pr-1">
              {matching.donors.length === 0 ? (
                <div className="space-y-2">
                  <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800 font-medium">
                    No nearby hospital has eligible transferable surplus. External procurement is recommended (see Procurement tab).
                  </div>
                  {matching.unsuitable_reasons?.map((u: any) => (
                    <div key={u.hospital_id} className="p-2.5 rounded border border-slate-200 text-xs bg-slate-50">
                      <span className="font-semibold">{u.hospital_name} ({u.distance_km} km):</span> {u.reason}
                    </div>
                  ))}
                </div>
              ) : (
                matching.donors.map((d) => (
                  <div key={d.hospital_id} className="p-3 rounded-xl border border-emerald-200 bg-emerald-50/30 space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="text-xs font-bold text-slate-900">{d.hospital_name}</div>
                        <div className="text-[11px] text-slate-500">
                          {d.distance_km} km • Batch {d.primary_batch.batch_number} (Exp: {d.primary_batch.expiry_date})
                        </div>
                      </div>
                      <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 text-[11px] font-bold">
                        Transferable: {d.transferable_surplus}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-600">{d.explanation}</div>
                    <button
                      type="button"
                      onClick={() => handleCreateProposal(d)}
                      className="w-full py-1.5 px-3 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold flex items-center justify-center gap-1.5"
                    >
                      <Send className="w-3.5 h-3.5" /> Propose Transfer ({d.recommended_transfer_qty} {selectedRequest?.unit})
                    </button>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </div>

      {/* Transfer Proposals: Incoming to Approve & Outgoing */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
            <ArrowLeftRight className="w-4 h-4 text-teal-600" />
            Incoming Proposals (Your Hospital as Donor — {proposals.incoming_to_approve.length})
          </h3>
          {proposals.incoming_to_approve.length === 0 ? (
            <p className="text-xs text-slate-500">No incoming transfer proposals for your hospital.</p>
          ) : (
            <div className="space-y-3">
              {proposals.incoming_to_approve.map((p) => (
                <div key={p.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-xs font-bold text-slate-900">
                        Proposal #{p.id}: {p.proposed_quantity} {p.unit} of {p.medicine_name} → {p.requesting_hospital_name}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Batch {p.batch_number} (Exp: {p.batch_expiry_date}) • {p.distance_km} km • Donor stock after: {p.donor_usable_after} (Min {p.donor_safety_stock})
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge status={p.request_priority} />
                      <StatusBadge status={p.status} />
                    </div>
                  </div>
                  <p className="text-[11px] text-slate-600">{p.recommendation_reason}</p>

                  {user?.role === 'Hospital Admin' && p.status === 'Pending' && (
                    <div className="flex gap-2 pt-1">
                      <button
                        onClick={() => handleProposalAction(p.id, 'approve')}
                        className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold flex items-center gap-1"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Revalidate & Approve
                      </button>
                      <button
                        onClick={() => handleProposalAction(p.id, 'reject')}
                        className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold flex items-center gap-1"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Reject
                      </button>
                    </div>
                  )}
                  {user?.role === 'Hospital Admin' && p.status === 'Approved' && (
                    <button
                      onClick={() => handleProposalAction(p.id, 'complete')}
                      className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold flex items-center gap-1"
                    >
                      <Truck className="w-3.5 h-3.5" /> Mark Simulated Transfer Completed
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-3">
            Outgoing Proposals (Your Hospital as Receiver — {proposals.outgoing_requests.length})
          </h3>
          {proposals.outgoing_requests.length === 0 ? (
            <p className="text-xs text-slate-500">No outgoing transfer proposals.</p>
          ) : (
            <div className="space-y-3">
              {proposals.outgoing_requests.map((p) => (
                <div key={p.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-xs font-bold text-slate-900">
                        Proposal #{p.id}: {p.proposed_quantity} {p.unit} of {p.medicine_name} ← {p.donor_hospital_name}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Batch {p.batch_number} (Exp: {p.batch_expiry_date}) • {p.distance_km} km
                      </div>
                    </div>
                    <StatusBadge status={p.status} />
                  </div>
                  <p className="text-[11px] text-slate-600">{p.recommendation_reason}</p>
                  {user?.role === 'Hospital Admin' && p.status === 'Approved' && (
                    <button
                      onClick={() => handleProposalAction(p.id, 'complete')}
                      className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold flex items-center gap-1"
                    >
                      <Truck className="w-3.5 h-3.5" /> Mark Simulated Transfer Completed
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
