'use client';

import React, { useState } from 'react';
import { Download, FileJson, FileText } from 'lucide-react';
import { apiClient } from '@/lib/api';

export const AuditLogsExport: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleExport = async (format: 'json' | 'csv') => {
    try {
      setLoading(true);
      setError(null);

      // Calculate date range (last 90 days)
      const endDate = new Date();
      const startDate = new Date();
      startDate.setDate(startDate.getDate() - 90);

      const startDateStr = startDate.toISOString().split('T')[0];
      const endDateStr = endDate.toISOString().split('T')[0];

      console.log(`Exporting audit logs: ${startDateStr} to ${endDateStr} (${format})`);
      
      await apiClient.exportCompliance(startDateStr, endDateStr, format as any);
      
    } catch (err) {
      console.error('Export failed:', err);
      setError(err instanceof Error ? err.message : 'Export failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow p-6">
      <h3 className="text-lg font-semibold text-slate-900 mb-4">Export Audit Logs</h3>
      
      <p className="text-slate-600 mb-4 text-sm">
        Export all audit logs from the last 90 days for external analysis and compliance reporting.
      </p>

      {error && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded text-red-800 text-sm">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4">
        <button
          onClick={() => handleExport('json')}
          disabled={loading}
          className="flex items-center justify-center gap-2 px-4 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          <FileJson className="w-5 h-5" />
          {loading ? 'Exporting...' : 'Export as JSON'}
        </button>

        <button
          onClick={() => handleExport('csv')}
          disabled={loading}
          className="flex items-center justify-center gap-2 px-4 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          <FileText className="w-5 h-5" />
          {loading ? 'Exporting...' : 'Export as CSV'}
        </button>
      </div>

      <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded text-sm text-blue-800">
        <p className="font-medium mb-1">📋 What's included:</p>
        <ul className="list-disc list-inside space-y-1 text-xs">
          <li>All LLM requests (allowed & blocked)</li>
          <li>Tool invocations and approvals</li>
          <li>Budget enforcement events</li>
          <li>Security violations (PII, secrets, residency)</li>
          <li>Timestamps and metadata</li>
        </ul>
      </div>
    </div>
  );
};
