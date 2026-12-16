'use client';

import React, { useEffect, useState } from 'react';
import { ChevronDown, ChevronUp, Edit2, Trash2, Copy } from 'lucide-react';
import { apiClient, Policy } from '@/lib/api';

export interface PoliciesTableProps {
  onEdit?: (policy: Policy) => void;
  onDelete?: (policyId: string) => void;
}

export const PoliciesTable: React.FC<PoliciesTableProps> = ({ onEdit, onDelete }) => {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedPolicyId, setExpandedPolicyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchPolicies();
  }, []);

  const fetchPolicies = async () => {
    try {
      setLoading(true);
      const data = await apiClient.getPolicies();
      setPolicies(data);
      setError(null);
    } catch (err) {
      console.error('Failed to fetch policies:', err);
      setError('Failed to load policies');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (policyId: string) => {
    if (!window.confirm('Are you sure you want to delete this policy?')) return;
    
    try {
      await apiClient.deletePolicy(policyId);
      setPolicies(policies.filter(p => p.id !== policyId));
      if (onDelete) onDelete(policyId);
    } catch (err) {
      console.error('Failed to delete policy:', err);
      setError('Failed to delete policy');
    }
  };

  const getEnforcementModeBadge = (mode: string) => {
    return mode === 'enforce' 
      ? 'bg-red-100 text-red-800' 
      : 'bg-yellow-100 text-yellow-800';
  };

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
    }).format(value);
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6 text-center">
        <div className="animate-pulse">Loading policies...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow p-6 border border-red-200 bg-red-50">
        <p className="text-red-800">{error}</p>
        <button
          onClick={fetchPolicies}
          className="mt-2 px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700"
        >
          Retry
        </button>
      </div>
    );
  }

  if (policies.length === 0) {
    return (
      <div className="bg-white rounded-lg shadow p-6 text-center text-slate-500">
        <p>No policies found. Create one to get started.</p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg shadow overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead className="bg-slate-50 border-b border-slate-200">
            <tr>
              <th className="px-6 py-3 text-left text-sm font-semibold text-slate-700">Policy Name</th>
              <th className="px-6 py-3 text-left text-sm font-semibold text-slate-700">Mode</th>
              <th className="px-6 py-3 text-left text-sm font-semibold text-slate-700">Daily Budget</th>
              <th className="px-6 py-3 text-left text-sm font-semibold text-slate-700">Monthly Budget</th>
              <th className="px-6 py-3 text-left text-sm font-semibold text-slate-700">Status</th>
              <th className="px-6 py-3 text-left text-sm font-semibold text-slate-700">Created</th>
              <th className="px-6 py-3 text-left text-sm font-semibold text-slate-700">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {policies.map((policy) => (
              <React.Fragment key={policy.id}>
                <tr className="hover:bg-slate-50 transition-colors">
                  <td className="px-6 py-4 font-medium text-slate-900">{policy.name}</td>
                  <td className="px-6 py-4">
                    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getEnforcementModeBadge(policy.config.enforcement_mode)}`}>
                      {policy.config.enforcement_mode.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-6 py-4 text-slate-700">
                    {formatCurrency(policy.config.daily_budget_usd)}
                  </td>
                  <td className="px-6 py-4 text-slate-700">
                    {formatCurrency(policy.config.monthly_budget_usd)}
                  </td>
                  <td className="px-6 py-4">
                    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                      policy.active 
                        ? 'bg-green-100 text-green-800' 
                        : 'bg-gray-100 text-gray-800'
                    }`}>
                      {policy.active ? '✓ Active' : '○ Inactive'}
                    </span>
                  </td>
                  <td className="px-6 py-4 text-sm text-slate-600">
                    {formatDate(policy.created_at)}
                  </td>
                  <td className="px-6 py-4">
                    <button
                      onClick={() => setExpandedPolicyId(expandedPolicyId === policy.id ? null : policy.id)}
                      className="inline-flex items-center text-blue-600 hover:text-blue-800 mr-2"
                      title="View details"
                    >
                      {expandedPolicyId === policy.id ? (
                        <ChevronUp className="w-4 h-4" />
                      ) : (
                        <ChevronDown className="w-4 h-4" />
                      )}
                    </button>
                    <button
                      onClick={() => onEdit && onEdit(policy)}
                      className="inline-flex items-center text-slate-600 hover:text-blue-600 mr-2"
                      title="Edit policy"
                    >
                      <Edit2 className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => handleDelete(policy.id)}
                      className="inline-flex items-center text-slate-600 hover:text-red-600"
                      title="Delete policy"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
                
                {expandedPolicyId === policy.id && (
                  <tr className="bg-slate-50">
                    <td colSpan={7} className="px-6 py-4">
                      <div className="grid grid-cols-2 gap-4">
                        <div>
                          <h4 className="font-semibold text-slate-900 mb-2">Configuration</h4>
                          <dl className="space-y-1 text-sm">
                            <div>
                              <dt className="font-medium text-slate-700">Session Cost Limit:</dt>
                              <dd className="text-slate-600">{formatCurrency(policy.config.max_session_cost_usd)}</dd>
                            </div>
                            <div>
                              <dt className="font-medium text-slate-700">Max Iterations:</dt>
                              <dd className="text-slate-600">{policy.config.max_iterations}</dd>
                            </div>
                            <div>
                              <dt className="font-medium text-slate-700">Max Identical Calls:</dt>
                              <dd className="text-slate-600">{policy.config.max_identical_calls}</dd>
                            </div>
                          </dl>
                        </div>
                        
                        <div>
                          <h4 className="font-semibold text-slate-900 mb-2">Security Settings</h4>
                          <dl className="space-y-1 text-sm">
                            <div>
                              <dt className="font-medium text-slate-700">PII Redaction:</dt>
                              <dd className="text-slate-600">{policy.config.pii_redaction_enabled ? '✓ Enabled' : '○ Disabled'}</dd>
                            </div>
                            <div>
                              <dt className="font-medium text-slate-700">Secret Scanning:</dt>
                              <dd className="text-slate-600">{policy.config.secret_scanning_enabled ? '✓ Enabled' : '○ Disabled'}</dd>
                            </div>
                          </dl>
                        </div>

                        <div>
                          <h4 className="font-semibold text-slate-900 mb-2">Allowed Models</h4>
                          <div className="flex flex-wrap gap-1">
                            {policy.config.allowed_models.map((model) => (
                              <span key={model} className="inline-block bg-blue-100 text-blue-800 px-2 py-1 rounded text-xs">
                                {model}
                              </span>
                            ))}
                          </div>
                        </div>

                        <div>
                          <h4 className="font-semibold text-slate-900 mb-2">Allowed Regions</h4>
                          <div className="flex flex-wrap gap-1">
                            {policy.config.allowed_regions && policy.config.allowed_regions.length > 0 ? (
                              policy.config.allowed_regions.map((region) => (
                                <span key={region} className="inline-block bg-green-100 text-green-800 px-2 py-1 rounded text-xs">
                                  {region}
                                </span>
                              ))
                            ) : (
                              <span className="text-slate-500 text-xs">No restrictions</span>
                            )}
                          </div>
                        </div>

                        <div>
                          <h4 className="font-semibold text-slate-900 mb-2">Allowed Providers</h4>
                          <div className="flex flex-wrap gap-1">
                            {policy.config.allowed_providers && policy.config.allowed_providers.length > 0 ? (
                              policy.config.allowed_providers.map((provider) => (
                                <span key={provider} className="inline-block bg-purple-100 text-purple-800 px-2 py-1 rounded text-xs">
                                  {provider}
                                </span>
                              ))
                            ) : (
                              <span className="text-slate-500 text-xs">No restrictions</span>
                            )}
                          </div>
                        </div>

                        <div>
                          <h4 className="font-semibold text-slate-900 mb-2">Blocked Tools</h4>
                          <div className="flex flex-wrap gap-1">
                            {policy.config.blocked_tools && policy.config.blocked_tools.length > 0 ? (
                              policy.config.blocked_tools.map((tool) => (
                                <span key={tool} className="inline-block bg-red-100 text-red-800 px-2 py-1 rounded text-xs">
                                  {tool}
                                </span>
                              ))
                            ) : (
                              <span className="text-slate-500 text-xs">None blocked</span>
                            )}
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
