'use client';

import React, { useState } from 'react';
import { X } from 'lucide-react';
import { PolicyConfig } from '@/lib/api';

interface PolicyEditorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSave: (config: PolicyConfig) => Promise<void>;
  initialConfig?: PolicyConfig;
  policyName?: string;
}

const DEFAULT_CONFIG: PolicyConfig = {
  enforcement_mode: 'shadow',
  daily_budget_usd: 50,
  monthly_budget_usd: 500,
  max_session_cost_usd: 25,
  max_iterations: 100,
  max_identical_calls: 3,
  allowed_models: ['gpt-4o', 'gpt-4-turbo', 'claude-3-sonnet'],
  allowed_aws_role_arns: ['arn:aws:iam::123456789012:role/agent-role'],
};

export function PolicyEditorModal({
  isOpen,
  onClose,
  onSave,
  initialConfig,
  policyName,
}: PolicyEditorModalProps) {
  const [config, setConfig] = useState<PolicyConfig>(initialConfig || DEFAULT_CONFIG);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<'json' | 'form'>('form');

  const jsonString = JSON.stringify(config, null, 2);

  const handleSave = async () => {
    try {
      setLoading(true);
      setError(null);
      await onSave(config);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save policy');
    } finally {
      setLoading(false);
    }
  };

  const handleJsonChange = (json: string) => {
    try {
      const parsed = JSON.parse(json);
      setConfig(parsed);
      setError(null);
    } catch (err) {
      setError('Invalid JSON');
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-lg shadow-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 p-6">
          <div>
            <h2 className="text-xl font-bold text-slate-900">
              {policyName ? `Edit Policy: ${policyName}` : 'Create New Policy'}
            </h2>
            <p className="text-sm text-slate-600 mt-1">Configure budget and enforcement rules</p>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-600"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        {/* Mode Tabs */}
        <div className="flex border-b border-slate-200 px-6 pt-4">
          {(['form', 'json'] as const).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`px-4 py-2 font-medium border-b-2 transition-colors ${
                mode === m
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              {m === 'form' ? 'Form' : 'JSON'}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="p-6">
          {error && (
            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-800">
              {error}
            </div>
          )}

          {mode === 'form' ? (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Enforcement Mode
                  </label>
                  <select
                    value={config.enforcement_mode}
                    onChange={(e) =>
                      setConfig({
                        ...config,
                        enforcement_mode: e.target.value as 'shadow' | 'enforce',
                      })
                    }
                    className="input w-full"
                  >
                    <option value="shadow">Shadow (Log Only)</option>
                    <option value="enforce">Enforce (Block)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Max Iterations
                  </label>
                  <input
                    type="number"
                    value={config.max_iterations}
                    onChange={(e) =>
                      setConfig({ ...config, max_iterations: parseInt(e.target.value) })
                    }
                    className="input w-full"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Daily Budget (USD)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={config.daily_budget_usd}
                    onChange={(e) =>
                      setConfig({ ...config, daily_budget_usd: parseFloat(e.target.value) })
                    }
                    className="input w-full"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Monthly Budget (USD)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={config.monthly_budget_usd}
                    onChange={(e) =>
                      setConfig({ ...config, monthly_budget_usd: parseFloat(e.target.value) })
                    }
                    className="input w-full"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Session Cost Cap (USD)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={config.max_session_cost_usd}
                    onChange={(e) =>
                      setConfig({ ...config, max_session_cost_usd: parseFloat(e.target.value) })
                    }
                    className="input w-full"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Max Identical Calls
                  </label>
                  <input
                    type="number"
                    value={config.max_identical_calls}
                    onChange={(e) =>
                      setConfig({ ...config, max_identical_calls: parseInt(e.target.value) })
                    }
                    className="input w-full"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Allowed Models (comma-separated)
                </label>
                <textarea
                  value={config.allowed_models.join(', ')}
                  onChange={(e) =>
                    setConfig({
                      ...config,
                      allowed_models: e.target.value.split(',').map((m) => m.trim()),
                    })
                  }
                  className="input w-full h-16 resize-none font-mono text-xs"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Allowed AWS Roles (comma-separated)
                </label>
                <textarea
                  value={config.allowed_aws_role_arns.join(', ')}
                  onChange={(e) =>
                    setConfig({
                      ...config,
                      allowed_aws_role_arns: e.target.value.split(',').map((r) => r.trim()),
                    })
                  }
                  className="input w-full h-16 resize-none font-mono text-xs"
                />
              </div>
            </div>
          ) : (
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-2">
                JSON Configuration
              </label>
              <textarea
                value={jsonString}
                onChange={(e) => handleJsonChange(e.target.value)}
                className="input w-full h-64 resize-none font-mono text-xs"
              />
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex gap-3 border-t border-slate-200 p-6">
          <button onClick={onClose} className="btn btn-secondary flex-1">
            Cancel
          </button>
          <button
            onClick={handleSave}
            disabled={loading || !!error}
            className="btn btn-primary flex-1 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {loading ? 'Saving...' : 'Save Policy'}
          </button>
        </div>
      </div>
    </div>
  );
}
