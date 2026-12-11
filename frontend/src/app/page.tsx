'use client';

import React, { useEffect, useState } from 'react';
import { RefreshCw, Plus } from 'lucide-react';
import { KPICards } from '@/components/KPICards';
import { AuditLogTable } from '@/components/AuditLogTable';
import { PolicyEditorModal } from '@/components/PolicyEditorModal';
import { apiClient, MetricsSummary, AuditLogResponse, PolicyConfig } from '@/lib/api';

export default function Dashboard() {
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [logs, setLogs] = useState<AuditLogResponse | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [policyModalOpen, setPolicyModalOpen] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [metricsData, logsData] = await Promise.all([
        apiClient.getMetricsSummary(),
        apiClient.getAuditLogs(currentPage, 50),
      ]);
      setMetrics(metricsData);
      setLogs(logsData);
    } catch (err) {
      console.error('Failed to fetch data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    // Refresh every 30 seconds
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, [currentPage]);

  const handleSavePolicy = async (config: PolicyConfig) => {
    try {
      await apiClient.createPolicy('New Policy', config);
      await fetchData();
    } catch (err) {
      throw err;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white shadow-sm sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">
                AI Workload Guardrail
              </h1>
              <p className="text-sm text-slate-600 mt-1">Control Plane Dashboard</p>
            </div>
            <div className="flex items-center gap-3">
              <button
                onClick={fetchData}
                className="btn btn-secondary"
              >
                <RefreshCw className="w-4 h-4 mr-2" />
                Refresh
              </button>
              <button
                onClick={() => setPolicyModalOpen(true)}
                className="btn btn-primary"
              >
                <Plus className="w-4 h-4 mr-2" />
                New Policy
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* KPI Cards */}
        <section className="mb-8">
          <KPICards metrics={metrics} loading={loading} />
        </section>

        {/* Audit Logs */}
        <section>
          <div className="mb-4">
            <h2 className="text-lg font-bold text-slate-900">Audit Log</h2>
            <p className="text-sm text-slate-600 mt-1">
              Real-time event log showing all requests, blocks, and security events
            </p>
          </div>
          <AuditLogTable
            logs={logs}
            loading={loading}
            onPageChange={setCurrentPage}
            currentPage={currentPage}
          />
        </section>
      </main>

      {/* Policy Editor Modal */}
      <PolicyEditorModal
        isOpen={policyModalOpen}
        onClose={() => setPolicyModalOpen(false)}
        onSave={handleSavePolicy}
      />

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white mt-16">
        <div className="max-w-7xl mx-auto px-6 py-6">
          <p className="text-xs text-slate-600 text-center">
            AI Workload Guardrail © 2025. Real-time metrics and audit logs.
          </p>
        </div>
      </footer>
    </div>
  );
}
