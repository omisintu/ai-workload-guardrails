'use client';

import React, { useEffect, useState } from 'react';
import { RefreshCw, Plus } from 'lucide-react';
import { KPICards } from '@/components/KPICards';
import { AuditLogTable } from '@/components/AuditLogTable';
import { PolicyEditorModal } from '@/components/PolicyEditorModal';
import { ApprovalQueue } from '@/components/ApprovalQueue';
import { ComplianceExport } from '@/components/ComplianceExport';
import { PoliciesTable } from '@/components/PoliciesTable';
import { AuditLogsExport } from '@/components/AuditLogsExport';
import { apiClient, MetricsSummary, AuditLogResponse, PolicyConfig, Policy } from '@/lib/api';

type TabType = 'overview' | 'policies' | 'approvals' | 'audit' | 'compliance';

export default function Dashboard() {
  const [activeTab, setActiveTab] = useState<TabType>('overview');
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [logs, setLogs] = useState<AuditLogResponse | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [policyModalOpen, setPolicyModalOpen] = useState(false);
  const [editingPolicy, setEditingPolicy] = useState<Policy | null>(null);

  const fetchData = async () => {
    setLoading(true);
    try {
      console.log('[Dashboard] Fetching data...');
      const [metricsData, logsData] = await Promise.all([
        apiClient.getMetricsSummary(),
        apiClient.getAuditLogs(currentPage, 50),
      ]);
      console.log('[Dashboard] Got metrics:', metricsData);
      console.log('[Dashboard] Got logs:', logsData);
      setMetrics(metricsData);
      setLogs(logsData);
    } catch (err) {
      console.error('[Dashboard] Failed to fetch data:', err);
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
      setPolicyModalOpen(false);
      await fetchData();
    } catch (err) {
      throw err;
    }
  };

  const handleEditPolicy = (policy: Policy) => {
    setEditingPolicy(policy);
    setPolicyModalOpen(true);
  };

  const tabs = [
    { id: 'overview' as TabType, label: 'Overview', icon: '📊' },
    { id: 'policies' as TabType, label: 'Policies', icon: '📋' },
    { id: 'approvals' as TabType, label: 'Approvals', icon: '✓' },
    { id: 'audit' as TabType, label: 'Audit', icon: '📝' },
    { id: 'compliance' as TabType, label: 'Compliance', icon: '🔐' },
  ];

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
                onClick={() => {
                  setEditingPolicy(null);
                  setPolicyModalOpen(true);
                }}
                className="btn btn-primary"
              >
                <Plus className="w-4 h-4 mr-2" />
                New Policy
              </button>
            </div>
          </div>

          {/* Tab Navigation */}
          <div className="flex gap-1 mt-4 border-b border-slate-200 overflow-x-auto">
            {tabs.map(tab => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`px-4 py-2 font-medium text-sm border-b-2 transition-colors whitespace-nowrap ${
                  activeTab === tab.id
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-slate-600 hover:text-slate-900'
                }`}
              >
                <span className="mr-2">{tab.icon}</span>
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Overview Tab */}
        {activeTab === 'overview' && (
          <>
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
          </>
        )}

        {/* Policies Tab */}
        {activeTab === 'policies' && (
          <>
            <div className="mb-6">
              <h2 className="text-lg font-bold text-slate-900">Policy Management</h2>
              <p className="text-sm text-slate-600 mt-1">
                View and manage enforcement policies for different agent workflows
              </p>
            </div>
            <PoliciesTable onEdit={handleEditPolicy} />
          </>
        )}

        {/* Approvals Tab */}
        {activeTab === 'approvals' && (
          <ApprovalQueue />
        )}

        {/* Audit Tab */}
        {activeTab === 'audit' && (
          <>
            <div className="mb-6">
              <h2 className="text-lg font-bold text-slate-900">Audit & Compliance Export</h2>
              <p className="text-sm text-slate-600 mt-1">
                Export audit logs and verify audit trail integrity
              </p>
            </div>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <AuditLogsExport />
              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold text-slate-900 mb-4">Audit Trail Integrity</h3>
                <p className="text-slate-600 mb-4 text-sm">
                  Verify that all audit logs have not been tampered with by checking the cryptographic hash chain.
                </p>
                <button
                  onClick={async () => {
                    try {
                      const result = await apiClient.verifyAuditIntegrity();
                      const status = result.status === 'VERIFIED' ? '✓ VERIFIED' : '⚠ TAMPERED';
                      alert(`Audit Integrity: ${status}\nRecords Checked: ${result.records_checked}`);
                    } catch (err) {
                      alert('Failed to verify integrity: ' + (err instanceof Error ? err.message : 'Unknown error'));
                    }
                  }}
                  className="w-full px-4 py-3 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors font-medium"
                >
                  Verify Hash Chain
                </button>
              </div>
            </div>
          </>
        )}

        {/* Compliance Tab */}
        {activeTab === 'compliance' && (
          <ComplianceExport />
        )}
      </main>

      {/* Policy Modal */}
      {policyModalOpen && (
        <PolicyEditorModal
          isOpen={policyModalOpen}
          onClose={() => {
            setPolicyModalOpen(false);
            setEditingPolicy(null);
          }}
          onSave={handleSavePolicy}
          initialPolicy={editingPolicy}
        />
      )}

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
