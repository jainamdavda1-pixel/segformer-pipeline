import React, { useState } from 'react';
import { AlertTriangle, Briefcase, MessageSquarePlus, Plus } from 'lucide-react';
import {
  AnalysisRecord,
  Investigation,
  InvestigationStatus,
} from '../types/docutrust';
import {
  addInvestigationNoteLive,
  BackendUnsupportedError,
  createInvestigationLive,
  updateInvestigationLive,
} from '../services/api';

const STATUSES: InvestigationStatus[] = ['Created', 'Pending', 'Under Review', 'Completed', 'Archived'];

export function InvestigationsPage({
  investigations,
  records,
  isLiveMode,
  apiBaseUrl,
  onSetInvestigations,
  onOpenDocument,
}: {
  investigations: Investigation[];
  records: AnalysisRecord[];
  isLiveMode: boolean;
  apiBaseUrl: string;
  onSetInvestigations: React.Dispatch<React.SetStateAction<Investigation[]>>;
  onOpenDocument: (rec: AnalysisRecord) => void;
}) {
  const [selectedId, setSelectedId] = useState<string>(investigations[0]?.investigation_id ?? '');
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [reviewer, setReviewer] = useState('Forensic Analyst');
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [noteText, setNoteText] = useState('');
  const [backendNotice, setBackendNotice] = useState<string | null>(null);

  const active = investigations.find((inv) => inv.investigation_id === selectedId) ?? investigations[0];

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setBackendNotice(null);

    if (isLiveMode) {
      try {
        const created = await createInvestigationLive(apiBaseUrl, {
          title: title.trim(),
          description: description.trim(),
          assigned_reviewer: reviewer.trim(),
          document_ids: selectedDocIds,
        });
        onSetInvestigations((prev) => [created, ...prev]);
        setSelectedId(created.investigation_id);
        setShowCreate(false);
        setTitle('');
        setDescription('');
        setSelectedDocIds([]);
      } catch (err) {
        if (err instanceof BackendUnsupportedError) {
          setBackendNotice(
            'Live backend does not yet implement POST /api/investigations. Switch to Demo Mode to test local investigation workflows.',
          );
        } else {
          setBackendNotice(err instanceof Error ? err.message : 'Failed to create investigation.');
        }
      }
      return;
    }

    const now = new Date().toISOString();
    const created: Investigation = {
      investigation_id: `INV-${Date.now().toString().slice(-6)}`,
      title: title.trim(),
      description: description.trim(),
      created_at: now,
      owner: 'Forensic Analyst',
      assigned_reviewer: reviewer.trim() || 'Unassigned',
      document_ids: selectedDocIds,
      status: 'Created',
      notes: [],
      activity: [
        {
          event_id: `AUD-${Date.now()}`,
          event_type: 'Reviewer assigned',
          actor: 'Forensic Analyst',
          target_id: title.trim(),
          detail: `Created investigation and assigned to ${reviewer}`,
          timestamp: now,
        },
      ],
    };
    onSetInvestigations((prev) => [created, ...prev]);
    setSelectedId(created.investigation_id);
    setShowCreate(false);
    setTitle('');
    setDescription('');
    setSelectedDocIds([]);
  };

  const handleStatusChange = async (nextStatus: InvestigationStatus) => {
    if (!active) return;
    setBackendNotice(null);

    if (isLiveMode) {
      try {
        const updated = await updateInvestigationLive(apiBaseUrl, active.investigation_id, {
          status: nextStatus,
        });
        onSetInvestigations((prev) =>
          prev.map((inv) => (inv.investigation_id === updated.investigation_id ? updated : inv)),
        );
      } catch (err) {
        setBackendNotice(
          err instanceof BackendUnsupportedError
            ? 'Live backend does not yet implement PATCH /api/investigations/{id}.'
            : err instanceof Error
              ? err.message
              : 'Status update failed.',
        );
      }
      return;
    }

    const now = new Date().toISOString();
    onSetInvestigations((prev) =>
      prev.map((inv) =>
        inv.investigation_id === active.investigation_id
          ? {
              ...inv,
              status: nextStatus,
              activity: [
                {
                  event_id: `AUD-${Date.now()}`,
                  event_type: 'Investigation status changed',
                  actor: 'Forensic Analyst',
                  target_id: inv.investigation_id,
                  detail: `Status changed to ${nextStatus}`,
                  timestamp: now,
                },
                ...inv.activity,
              ],
            }
          : inv,
      ),
    );
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!active || !noteText.trim()) return;
    setBackendNotice(null);

    if (isLiveMode) {
      try {
        const note = await addInvestigationNoteLive(apiBaseUrl, active.investigation_id, {
          author: 'Forensic Analyst',
          content: noteText.trim(),
        });
        onSetInvestigations((prev) =>
          prev.map((inv) =>
            inv.investigation_id === active.investigation_id
              ? { ...inv, notes: [note, ...inv.notes] }
              : inv,
          ),
        );
        setNoteText('');
      } catch (err) {
        setBackendNotice(
          err instanceof BackendUnsupportedError
            ? 'Live backend does not yet implement POST /api/investigations/{id}/notes.'
            : err instanceof Error
              ? err.message
              : 'Failed to save note.',
        );
      }
      return;
    }

    const now = new Date().toISOString();
    onSetInvestigations((prev) =>
      prev.map((inv) =>
        inv.investigation_id === active.investigation_id
          ? {
              ...inv,
              notes: [
                {
                  note_id: `NOTE-${Date.now().toString().slice(-4)}`,
                  target_id: inv.investigation_id,
                  author: 'Forensic Analyst',
                  role: 'Reviewer',
                  content: noteText.trim(),
                  created_at: now,
                },
                ...inv.notes,
              ],
              activity: [
                {
                  event_id: `AUD-${Date.now()}`,
                  event_type: 'Reviewer note added',
                  actor: 'Forensic Analyst',
                  target_id: inv.investigation_id,
                  detail: 'Added reviewer note',
                  timestamp: now,
                },
                ...inv.activity,
              ],
            }
          : inv,
      ),
    );
    setNoteText('');
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Investigations</h1>
          <p className="mt-1 text-sm text-slate-600">
            Organise multi-document cases, assign reviewers, and track case status and notes.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate((s) => !s)}
          className="inline-flex items-center gap-1.5 rounded-md bg-[#1d4ed8] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#1e40af]"
        >
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          New Investigation
        </button>
      </div>

      {backendNotice && (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{backendNotice}</span>
        </div>
      )}

      {showCreate && (
        <form onSubmit={handleCreate} className="space-y-4 rounded-lg border border-slate-200 bg-white p-5 text-xs">
          <h2 className="text-sm font-semibold text-slate-900">Create Investigation Case</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="inv-title" className="block font-medium text-slate-700">Title</label>
              <input
                id="inv-title"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5"
                placeholder="e.g. Supplier Invoice Audit"
              />
            </div>
            <div>
              <label htmlFor="inv-reviewer" className="block font-medium text-slate-700">Assigned Reviewer</label>
              <input
                id="inv-reviewer"
                value={reviewer}
                onChange={(e) => setReviewer(e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5"
              />
            </div>
          </div>
          <div>
            <label htmlFor="inv-desc" className="block font-medium text-slate-700">Description</label>
            <textarea
              id="inv-desc"
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5"
            />
          </div>
          <div>
            <div className="font-medium text-slate-700">Attach Documents</div>
            <div className="mt-1.5 flex flex-wrap gap-2">
              {records.map((r) => {
                const checked = selectedDocIds.includes(r.document_id);
                return (
                  <label key={r.document_id} className="inline-flex items-center gap-1.5 rounded border border-slate-200 px-2.5 py-1">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setSelectedDocIds((prev) =>
                          checked ? prev.filter((id) => id !== r.document_id) : [...prev, r.document_id],
                        )
                      }
                    />
                    <span>{r.filename}</span>
                  </label>
                );
              })}
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowCreate(false)} className="rounded border border-slate-200 px-3 py-1.5">
              Cancel
            </button>
            <button type="submit" className="rounded bg-[#1d4ed8] px-3.5 py-1.5 font-medium text-white">
              Create Case
            </button>
          </div>
        </form>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-4">
          <h2 className="text-sm font-semibold text-slate-900">Cases ({investigations.length})</h2>
          {investigations.length === 0 ? (
            <p className="text-xs text-slate-500">
              {isLiveMode
                ? 'No backend investigations loaded.'
                : 'No investigations yet. Click "New Investigation" to create one.'}
            </p>
          ) : (
            <ul className="space-y-2">
              {investigations.map((inv) => (
                <li key={inv.investigation_id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(inv.investigation_id)}
                    className={`w-full rounded-md border p-3 text-left text-xs ${
                      active?.investigation_id === inv.investigation_id
                        ? 'border-[#1d4ed8] bg-blue-50/60'
                        : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-slate-800">{inv.investigation_id}</span>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
                        {inv.status}
                      </span>
                    </div>
                    <div className="mt-1 font-medium text-slate-900">{inv.title}</div>
                    <div className="mt-0.5 text-[11px] text-slate-500">
                      {inv.document_ids.length} document(s) · {inv.assigned_reviewer}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {active && (
          <div className="space-y-5 lg:col-span-2">
            <div className="rounded-lg border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 font-mono text-xs text-slate-500">
                    <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>{active.investigation_id}</span>
                  </div>
                  <h2 className="mt-1 text-lg font-bold text-slate-900">{active.title}</h2>
                  <p className="mt-1 text-sm text-slate-600">{active.description}</p>
                </div>
                <div>
                  <label htmlFor="case-status-select" className="sr-only">Investigation status</label>
                  <select
                    id="case-status-select"
                    value={active.status}
                    onChange={(e) => handleStatusChange(e.target.value as InvestigationStatus)}
                    className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium"
                  >
                    {STATUSES.map((st) => (
                      <option key={st} value={st}>{st}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="mt-3 flex flex-wrap gap-4 border-t border-slate-100 pt-3 font-mono text-[11px] text-slate-500">
                <span>Owner: {active.owner}</span>
                <span>Reviewer: {active.assigned_reviewer}</span>
                <span>Created: {new Date(active.created_at).toLocaleString()}</span>
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-5">
              <h3 className="text-sm font-semibold text-slate-900">
                Associated Documents ({active.document_ids.length})
              </h3>
              <div className="mt-3 space-y-2">
                {active.document_ids.map((docId) => {
                  const rec = records.find((r) => r.document_id === docId);
                  return (
                    <div
                      key={docId}
                      className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs"
                    >
                      <div>
                        <span className="font-medium text-slate-900">{rec?.filename ?? docId}</span>
                        {rec && (
                          <span className="ml-2 font-mono text-[11px] text-slate-500">
                            {rec.outcome} · {rec.findings.length} finding(s)
                          </span>
                        )}
                      </div>
                      {rec && (
                        <button
                          type="button"
                          onClick={() => onOpenDocument(rec)}
                          className="font-medium text-[#1d4ed8] hover:underline"
                        >
                          Open Analysis
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-5">
              <h3 className="text-sm font-semibold text-slate-900">Reviewer Notes</h3>
              <form onSubmit={handleAddNote} className="mt-3 flex gap-2">
                <input
                  type="text"
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  placeholder="Add an analyst observation or review decision..."
                  className="flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1 rounded-md bg-[#1d4ed8] px-3 py-1.5 text-xs font-medium text-white"
                >
                  <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add Note
                </button>
              </form>
              <ul className="mt-3 space-y-2 text-xs">
                {active.notes.map((n) => (
                  <li key={n.note_id} className="rounded border border-slate-100 bg-slate-50 p-3">
                    <div className="flex justify-between text-[11px] text-slate-500">
                      <span className="font-semibold text-slate-800">{n.author} ({n.role})</span>
                      <span className="font-mono">{new Date(n.created_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1 text-slate-700">{n.content}</p>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
