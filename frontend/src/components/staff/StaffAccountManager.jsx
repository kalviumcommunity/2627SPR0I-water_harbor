import { useState, useEffect, useCallback } from 'react';
import { UserCheck, Shield, Plus, Power, AlertCircle, CheckCircle2, X } from 'lucide-react';
import { fetchStaffAccounts, createStaffAccount, toggleStaffAccountActive } from '../../lib/api';
import { formatDateTime } from '../../utils/formatTime';

const INITIAL_FORM = {
  identifier: '',
  display_name: '',
  access_key: '',
  role: 'technician',
};

export function StaffAccountManager({ currentStaffId }) {
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [showAddForm, setShowAddForm] = useState(false);
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [togglingId, setTogglingId] = useState(null);

  const loadAccounts = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await fetchStaffAccounts();
      setAccounts(data);
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to load staff accounts.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function init() {
      try {
        const data = await fetchStaffAccounts();
        if (!cancelled) {
          setAccounts(data);
          setLoading(false);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err?.response?.data?.detail || 'Failed to load staff accounts.');
          setLoading(false);
        }
      }
    }
    init();
    return () => {
      cancelled = true;
    };
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');

    if (!form.identifier.trim() || !form.display_name.trim() || !form.access_key.trim()) {
      setError('All fields are required.');
      return;
    }

    if (form.access_key !== form.access_key.trim()) {
      setError('Access key must not have leading or trailing whitespace.');
      return;
    }

    if (form.access_key.length < 12) {
      setError('Access key must be at least 12 characters long.');
      return;
    }

    setSubmitting(true);
    try {
      const created = await createStaffAccount({
        identifier: form.identifier.trim().toLowerCase(),
        display_name: form.display_name.trim(),
        access_key: form.access_key,
        role: form.role,
      });
      setSuccessMsg(`Provisioned staff account "${created.display_name}" (${created.identifier}) successfully.`);
      setForm(INITIAL_FORM);
      setShowAddForm(false);
      await loadAccounts();
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to create staff account.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleActive = async (account) => {
    if (account.id === currentStaffId) return;

    setError('');
    setSuccessMsg('');
    setTogglingId(account.id);
    try {
      const updated = await toggleStaffAccountActive(account.id);
      setSuccessMsg(
        `Staff account "${updated.display_name}" is now ${updated.is_active ? 'Active' : 'Deactivated'}.`
      );
      await loadAccounts();
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to change staff account status.');
    } finally {
      setTogglingId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* ── Section Header ───────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#DFE6F0] pb-4">
        <div>
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-[#102454]" />
            <h2 className="text-base sm:text-lg font-bold font-heading text-[#102454]">
              Staff Account Administration
            </h2>
          </div>
          <p className="text-xs text-[#5A6B87] mt-0.5">
            Provision technician accounts, configure role permissions, and manage active status.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            setShowAddForm((prev) => !prev);
            setError('');
            setSuccessMsg('');
          }}
          className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-lg bg-[#102454] hover:bg-[#183375] text-white shadow-xs transition-colors cursor-pointer"
        >
          {showAddForm ? (
            <>
              <X className="w-3.5 h-3.5" />
              <span>Cancel</span>
            </>
          ) : (
            <>
              <Plus className="w-3.5 h-3.5" />
              <span>Provision Staff Member</span>
            </>
          )}
        </button>
      </div>

      {/* Notifications */}
      {error && (
        <div
          role="alert"
          className="p-3 bg-[#FDF2F2] border border-[#F8C9C9] rounded-xl text-xs font-medium text-[#B91C1C] flex items-center gap-2"
        >
          <AlertCircle className="w-4 h-4 shrink-0 text-[#D94B4B]" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="p-3 bg-[#EBF6EE] border border-[#D2EDD9] rounded-xl text-xs font-medium text-[#2F8A57] flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0 text-[#2F8A57]" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* ── Provision Account Form ──────────────────────────────────── */}
      {showAddForm && (
        <form
          onSubmit={handleCreate}
          className="bg-white border border-[#DFE6F0] rounded-xl p-5 shadow-xs space-y-4"
        >
          <h3 className="text-sm font-bold text-[#102454] font-heading">
            Provision New Staff Account
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-[#334155] mb-1">
                Account Identifier (Login ID)
              </label>
              <input
                type="text"
                value={form.identifier}
                onChange={(e) => setForm({ ...form, identifier: e.target.value })}
                placeholder="e.g. tech-kumar, staff-3"
                required
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#102454] focus:border-[#102454]"
              />
              <span className="text-[10px] text-slate-500 mt-0.5 block">
                Lowercase unique username used during login
              </span>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#334155] mb-1">
                Display Name
              </label>
              <input
                type="text"
                value={form.display_name}
                onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                placeholder="e.g. Suresh Kumar"
                required
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#102454] focus:border-[#102454]"
              />
              <span className="text-[10px] text-slate-500 mt-0.5 block">
                Visible name displayed on audits and queue assignments
              </span>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#334155] mb-1">
                Access Key (Password)
              </label>
              <input
                type="password"
                value={form.access_key}
                onChange={(e) => setForm({ ...form, access_key: e.target.value })}
                placeholder="Minimum 12 characters"
                required
                minLength={12}
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#102454] focus:border-[#102454]"
              />
              <span className="text-[10px] text-slate-500 mt-0.5 block">
                Hashed securely before storage in database
              </span>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#334155] mb-1">
                Role &amp; Permissions
              </label>
              <select
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#102454] focus:border-[#102454] bg-white"
              >
                <option value="technician">Technician (Queue triage &amp; repairs)</option>
                <option value="admin">Administrator (Full infrastructure access)</option>
              </select>
              <span className="text-[10px] text-slate-500 mt-0.5 block">
                Admins can modify campus infrastructure and staff accounts
              </span>
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#DFE6F0]">
            <button
              type="button"
              onClick={() => setShowAddForm(false)}
              className="px-3.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-1.5 text-xs font-semibold text-white bg-[#102454] hover:bg-[#183375] rounded-lg cursor-pointer disabled:opacity-50"
            >
              {submitting ? 'Provisioning...' : 'Provision Account'}
            </button>
          </div>
        </form>
      )}

      {/* ── Accounts List Table ─────────────────────────────────────── */}
      <div className="bg-white border border-[#DFE6F0] rounded-xl overflow-hidden shadow-xs">
        {loading ? (
          <div className="p-8 text-center text-xs text-[#5A6B87]">
            Loading staff accounts...
          </div>
        ) : accounts.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#5A6B87]">
            No staff accounts found.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#FAFBFD] border-b border-[#DFE6F0] text-[#5A6B87]">
                <tr>
                  <th className="px-4 py-3 font-semibold">Staff Member</th>
                  <th className="px-4 py-3 font-semibold">Identifier</th>
                  <th className="px-4 py-3 font-semibold">Role</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Created</th>
                  <th className="px-4 py-3 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {accounts.map((acc) => {
                  const isCurrent = acc.id === currentStaffId;
                  return (
                    <tr key={acc.id} className="hover:bg-slate-50/75 transition-colors">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-[#102454]">{acc.display_name}</div>
                        {isCurrent && (
                          <span className="text-[10px] text-blue-600 font-medium">(Current Session)</span>
                        )}
                      </td>
                      <td className="px-4 py-3 font-mono text-[11px] text-[#334155]">
                        {acc.identifier}
                      </td>
                      <td className="px-4 py-3">
                        {acc.role === 'admin' ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#EFF6FF] text-[#1E40AF] border border-[#BFDBFE]">
                            <Shield className="w-3 h-3 text-[#1E40AF]" />
                            Admin
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#F1F5F9] text-[#475569] border border-[#CBD5E1]">
                            <UserCheck className="w-3 h-3 text-[#475569]" />
                            Technician
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {acc.is_active ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#EBF6EE] text-[#2F8A57] border border-[#D2EDD9]">
                            <span className="w-1.5 h-1.5 rounded-full bg-[#2F8A57]" />
                            Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#FDF2F2] text-[#D94B4B] border border-[#F9D3D3]">
                            <span className="w-1.5 h-1.5 rounded-full bg-[#D94B4B]" />
                            Inactive
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-[11px] text-[#8C9CB3]">
                        {formatDateTime(acc.created_at)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        {isCurrent ? (
                          <span className="text-[11px] text-slate-400 italic">Self</span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleToggleActive(acc)}
                            disabled={togglingId === acc.id}
                            className={`inline-flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-semibold transition-colors cursor-pointer disabled:opacity-50 ${
                              acc.is_active
                                ? 'border border-red-200 text-red-600 hover:bg-red-50'
                                : 'border border-emerald-200 text-emerald-700 hover:bg-emerald-50'
                            }`}
                          >
                            <Power className="w-3 h-3" />
                            <span>
                              {togglingId === acc.id
                                ? 'Updating...'
                                : acc.is_active
                                ? 'Deactivate'
                                : 'Reactivate'}
                            </span>
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export default StaffAccountManager;
