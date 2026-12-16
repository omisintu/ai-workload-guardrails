'use client';

import React, { useState } from 'react';
import { Download, Loader, CheckCircle } from 'lucide-react';
import { apiClient } from '@/lib/api';

type ExportFormat = 'json' | 'csv' | 'pdf';

export function ComplianceExport() {
  const [startDate, setStartDate] = useState(
    new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString().split('T')[0]
  );
  const [endDate, setEndDate] = useState(
    new Date().toISOString().split('T')[0]
  );
  const [format, setFormat] = useState<ExportFormat>('json');
  const [loading, setLoading] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [verificationResult, setVerificationResult] = useState<{
    status: string;
    records_checked: number;
    tampered: boolean;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleExport = async () => {
    setLoading(true);
    setError(null);
    try {
      await apiClient.exportCompliance(startDate, endDate, format);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed');
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async () => {
    setVerifying(true);
    setError(null);
    try {
      const result = await apiClient.verifyAuditIntegrity();
      setVerificationResult(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* Export Section */}
      <div className="bg-white border border-slate-200 rounded-lg p-6">
        <h3 className="text-lg font-bold text-slate-900 mb-4">
          Export Compliance Evidence
        </h3>
        <p className="text-sm text-slate-600 mb-6">
          Generate compliance reports mapped to EU AI Act Article 12 & SOC2 controls
        </p>

        <div className="space-y-4">
          {/* Date Range */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                Start Date
              </label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                disabled={loading}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                End Date
              </label>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                disabled={loading}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          {/* Format Selection */}
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-2">
              Export Format
            </label>
            <div className="flex gap-3">
              {(['json', 'csv', 'pdf'] as ExportFormat[]).map(fmt => (
                <label key={fmt} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="radio"
                    name="format"
                    value={fmt}
                    checked={format === fmt}
                    onChange={(e) => setFormat(e.target.value as ExportFormat)}
                    disabled={loading}
                    className="w-4 h-4"
                  />
                  <span className="text-sm font-medium text-slate-700 uppercase">{fmt}</span>
                </label>
              ))}
            </div>
          </div>

          {/* Export Button */}
          <button
            onClick={handleExport}
            disabled={loading}
            className="btn btn-primary w-full"
          >
            {loading ? (
              <>
                <Loader className="w-4 h-4 mr-2 animate-spin" />
                Generating...
              </>
            ) : (
              <>
                <Download className="w-4 h-4 mr-2" />
                Export {format.toUpperCase()} Report
              </>
            )}
          </button>

          {/* Compliance Framework Info */}
          <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded text-xs text-blue-800">
            <p className="font-semibold mb-1">Included Controls:</p>
            <ul className="list-disc list-inside space-y-1">
              <li>EU AI Act Article 12: Record-keeping & audit trails</li>
              <li>EU AI Act Article 14: Human oversight & approvals</li>
              <li>GDPR Article 32 & SOC2 CC6.1: Data security & access control</li>
            </ul>
          </div>
        </div>
      </div>

      {/* Verification Section */}
      <div className="bg-white border border-slate-200 rounded-lg p-6">
        <h3 className="text-lg font-bold text-slate-900 mb-4">
          Verify Audit Integrity
        </h3>
        <p className="text-sm text-slate-600 mb-4">
          Cryptographically verify that audit logs have not been tampered with or deleted
        </p>

        <button
          onClick={handleVerify}
          disabled={verifying}
          className="btn btn-secondary w-full"
        >
          {verifying ? (
            <>
              <Loader className="w-4 h-4 mr-2 animate-spin" />
              Verifying...
            </>
          ) : (
            <>
              <CheckCircle className="w-4 h-4 mr-2" />
              Verify Hash Chain
            </>
          )}
        </button>

        {/* Verification Result */}
        {verificationResult && (
          <div
            className={`mt-4 p-4 rounded-lg ${
              verificationResult.tampered
                ? 'bg-red-50 border border-red-200 text-red-800'
                : 'bg-green-50 border border-green-200 text-green-800'
            }`}
          >
            <p className="font-semibold mb-2">
              {verificationResult.tampered ? '⚠️ Tampering Detected' : '✅ All Logs Verified'}
            </p>
            <p className="text-sm">
              {verificationResult.records_checked} records checked • Status:{' '}
              <span className="font-mono font-semibold">{verificationResult.status}</span>
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
