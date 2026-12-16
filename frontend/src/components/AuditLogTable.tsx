'use client';

import React, { useState, useEffect } from 'react';
import { ChevronLeft, ChevronRight, Loader } from 'lucide-react';
import { AuditLogEntry, AuditLogResponse } from '@/lib/api';

interface AuditLogTableProps {
  logs: AuditLogResponse | null;
  loading: boolean;
  onPageChange: (page: number) => void;
  currentPage: number;
}

function getStatusBadge(eventType: string, payload: Record<string, any> | undefined) {
  if (eventType === 'llm_request') {
    const status = payload?.status || 'unknown';
    if (status === 'allowed') {
      return <span className="badge badge-allowed">ALLOWED</span>;
    } else if (status === 'blocked') {
      return <span className="badge badge-blocked">BLOCKED</span>;
    } else if (status === 'shadow_violation') {
      return <span className="badge badge-shadow">SHADOW_VIOLATION</span>;
    }
  }

  if (eventType === 'budget_violation') {
    return <span className="badge badge-blocked">BUDGET_EXCEEDED</span>;
  }

  if (eventType === 'loop_circuit_breaker') {
    return <span className="badge badge-blocked">LOOP_TRIPPED</span>;
  }

  if (eventType === 'sts_credential_issued') {
    return <span className="badge badge-allowed">STS_ISSUED</span>;
  }

  if (eventType === 'sts_denied') {
    return <span className="badge badge-blocked">STS_DENIED</span>;
  }

  return <span className="badge bg-slate-100 text-slate-700">{eventType}</span>;
}

function formatDate(isoString: string) {
  const date = new Date(isoString);
  return date.toLocaleString();
}

function formatSessionId(id: string | null) {
  if (!id) return '-';
  return id.substring(0, 8) + '...';
}

export function AuditLogTable({ logs, loading, onPageChange, currentPage }: AuditLogTableProps) {
  if (loading && !logs) {
    return (
      <div className="card">
        <div className="flex items-center justify-center py-12">
          <Loader className="w-6 h-6 text-slate-400 animate-spin" />
        </div>
      </div>
    );
  }

  if (!logs || logs.items.length === 0) {
    return (
      <div className="card">
        <div className="text-center py-12">
          <p className="text-slate-600">No audit logs found</p>
        </div>
      </div>
    );
  }

  return (
    <div className="card">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200">
              <th className="text-left py-3 px-4 font-semibold text-slate-700">Time</th>
              <th className="text-left py-3 px-4 font-semibold text-slate-700">Event</th>
              <th className="text-left py-3 px-4 font-semibold text-slate-700">Status</th>
              <th className="text-left py-3 px-4 font-semibold text-slate-700">Session</th>
              <th className="text-left py-3 px-4 font-semibold text-slate-700">Cost</th>
              <th className="text-left py-3 px-4 font-semibold text-slate-700">Model</th>
            </tr>
          </thead>
          <tbody>
            {logs.items.map((log) => (
              <tr key={log.id} className="border-b border-slate-100 hover:bg-slate-50">
                <td className="py-3 px-4 text-xs text-slate-600">
                  {formatDate(log.created_at)}
                </td>
                <td className="py-3 px-4 text-sm text-slate-900">{log.event_type}</td>
                <td className="py-3 px-4">{getStatusBadge(log.event_type, log.payload)}</td>
                <td className="py-3 px-4 text-xs font-mono text-slate-600">
                  {formatSessionId(log.session_id)}
                </td>
                <td className="py-3 px-4 text-sm font-semibold text-slate-900">
                  ${(log.payload?.cost_usd || 0).toFixed(4)}
                </td>
                <td className="py-3 px-4 text-xs text-slate-600">
                  {log.payload?.model || '-'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between mt-6 pt-4 border-t border-slate-200">
        <p className="text-xs text-slate-600">
          Page {logs.page} of {logs.total_pages} ({logs.total} total)
        </p>
        <div className="flex items-center gap-2">
          <button
            onClick={() => onPageChange(logs.page - 1)}
            disabled={logs.page === 1}
            className="btn btn-secondary disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <span className="text-sm text-slate-600">{logs.page}</span>
          <button
            onClick={() => onPageChange(logs.page + 1)}
            disabled={logs.page >= logs.total_pages}
            className="btn btn-secondary disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
