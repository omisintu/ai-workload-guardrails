'use client';

import React, { useEffect, useState } from 'react';
import { CheckCircle, XCircle, Clock, AlertCircle } from 'lucide-react';
import { apiClient, ToolApprovalRequest } from '@/lib/api';

export function ApprovalQueue() {
  const [approvals, setApprovals] = useState<ToolApprovalRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [resolvingId, setResolvingId] = useState<string | null>(null);

  const fetchApprovals = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getApprovals();
      setApprovals(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load approvals');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchApprovals();
    // Refresh every 10 seconds
    const interval = setInterval(fetchApprovals, 10000);
    return () => clearInterval(interval);
  }, []);

  const handleResolve = async (id: string, decision: 'APPROVED' | 'REJECTED') => {
    setResolvingId(id);
    try {
      await apiClient.resolveApproval(id, decision, 'demo-user@acme.com');
      await fetchApprovals();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resolve approval');
    } finally {
      setResolvingId(null);
    }
  };

  const getStatusBadge = (status: string) => {
    const badgeClasses = "inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-semibold";
    switch (status) {
      case 'PENDING':
        return <span className={`${badgeClasses} bg-yellow-100 text-yellow-800`}><Clock className="w-3 h-3" /> Pending</span>;
      case 'APPROVED':
        return <span className={`${badgeClasses} bg-green-100 text-green-800`}><CheckCircle className="w-3 h-3" /> Approved</span>;
      case 'REJECTED':
        return <span className={`${badgeClasses} bg-red-100 text-red-800`}><XCircle className="w-3 h-3" /> Rejected</span>;
      case 'EXPIRED':
        return <span className={`${badgeClasses} bg-gray-100 text-gray-800`}><AlertCircle className="w-3 h-3" /> Expired</span>;
      default:
        return <span className={`${badgeClasses} bg-gray-100 text-gray-800`}>{status}</span>;
    }
  };

  const pendingApprovals = approvals.filter(a => a.status === 'PENDING');
  const otherApprovals = approvals.filter(a => a.status !== 'PENDING');

  if (loading && approvals.length === 0) {
    return <div className="text-center text-slate-600 py-8">Loading approvals...</div>;
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* Pending Section */}
      {pendingApprovals.length > 0 && (
        <div>
          <h3 className="text-lg font-bold text-slate-900 mb-4">
            Pending Approvals ({pendingApprovals.length})
          </h3>
          <div className="space-y-3">
            {pendingApprovals.map(approval => (
              <div
                key={approval.id}
                className="border border-yellow-200 bg-yellow-50 rounded-lg p-4"
              >
                <div className="flex items-start justify-between mb-3">
                  <div className="flex-1">
                    <div className="flex items-center gap-3">
                      <h4 className="font-semibold text-slate-900">{approval.tool_name}</h4>
                      {getStatusBadge(approval.status)}
                    </div>
                    <p className="text-xs text-slate-600 mt-1">
                      Agent: {approval.agent_id} | Request: {approval.request_id}
                    </p>
                  </div>
                </div>

                {/* Arguments Display */}
                <div className="mb-3 bg-white rounded p-3 text-sm font-mono text-slate-700 max-h-32 overflow-auto">
                  <pre>{JSON.stringify(approval.tool_arguments, null, 2)}</pre>
                </div>

                {/* Action Buttons */}
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleResolve(approval.id, 'APPROVED')}
                    disabled={resolvingId === approval.id}
                    className="btn btn-primary btn-sm flex-1"
                  >
                    <CheckCircle className="w-4 h-4 mr-1" />
                    Approve
                  </button>
                  <button
                    onClick={() => handleResolve(approval.id, 'REJECTED')}
                    disabled={resolvingId === approval.id}
                    className="btn btn-danger btn-sm flex-1"
                  >
                    <XCircle className="w-4 h-4 mr-1" />
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Historical Section */}
      {otherApprovals.length > 0 && (
        <div>
          <h3 className="text-lg font-bold text-slate-900 mb-4">
            Recent History ({otherApprovals.length})
          </h3>
          <div className="border border-slate-200 rounded-lg overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  <th className="text-left px-4 py-2">Tool</th>
                  <th className="text-left px-4 py-2">Agent</th>
                  <th className="text-left px-4 py-2">Status</th>
                  <th className="text-left px-4 py-2">Reviewed By</th>
                  <th className="text-left px-4 py-2">Time</th>
                </tr>
              </thead>
              <tbody>
                {otherApprovals.map(approval => (
                  <tr key={approval.id} className="border-b border-slate-200 hover:bg-slate-50">
                    <td className="px-4 py-3 font-semibold text-slate-900">{approval.tool_name}</td>
                    <td className="px-4 py-3 text-slate-700">{approval.agent_id}</td>
                    <td className="px-4 py-3">{getStatusBadge(approval.status)}</td>
                    <td className="px-4 py-3 text-slate-600">{approval.reviewed_by || '-'}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {approval.reviewed_at
                        ? new Date(approval.reviewed_at).toLocaleString()
                        : new Date(approval.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {approvals.length === 0 && !loading && (
        <div className="text-center py-12">
          <CheckCircle className="w-12 h-12 mx-auto text-green-500 mb-3 opacity-50" />
          <p className="text-slate-600">No approvals to review</p>
        </div>
      )}
    </div>
  );
}
